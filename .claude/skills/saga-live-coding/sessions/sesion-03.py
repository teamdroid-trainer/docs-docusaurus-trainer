"""Generates the live-coding guide of session 3 from the `session3` branches.

    python .claude/skills/saga-live-coding/sessions/sesion-03.py <backend-root>

Writes docs/backend-java-quarkus/11-saga-sesion-03/03-live-coding-compensacion.mdx.
Edit the narrative here, never the generated page.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import livecode as L  # noqa: E402

BACKEND = sys.argv[1]
BRANCH = 'session3'
ROOT = HERE.parents[3]
OUT = ROOT / 'docs/backend-java-quarkus/11-saga-sesion-03/03-live-coding-compensacion.mdx'


def c(alias, rel, **kw):
    return L.code(BACKEND, alias, rel, BRANCH, **kw)


def new(alias, rel, **kw):
    """A file that does not exist yet."""
    return f'Crea el archivo en `{alias}`:\n\n' + c(alias, rel, **kw)


def edit(alias, rel, **kw):
    """A file that already exists: the block is the whole file, new lines highlighted."""
    return 'Agrega las líneas resaltadas; el bloque muestra el archivo completo:\n\n' + c(alias, rel, **kw)


def props(alias, start, end=None, suffix=''):
    return (f'Agrega al final de `application.properties` de `{alias}`:\n\n'
            + L.code(BACKEND, alias, 'resources/application.properties', BRANCH,
                     snippet=(start, end), title_suffix=suffix))


def delete(alias, rel):
    """A file the step removes."""
    return f'Borra el archivo `{alias} › {rel}`.'


def drop(alias, line):
    """A line of application.properties the step removes."""
    return f'Borra la línea `{line}` de `application.properties` de `{alias}`.'


T = 'transfers'
C = 'accounts'

page = f'''---
id: s03-live-coding-compensacion
title: "3. Live coding: compensación y robustez"
sidebar_label: "3. Live coding: compensación"
description: "Guía paso a paso de la sesión 3: 20 pasos para publicar con outbox, compensar un crédito rechazado, ignorar mensajes repetidos y apartar en una DLQ los que no se pueden procesar."
---

{{/* Página generada por .claude/skills/saga-live-coding/sessions/sesion-03.py. No la edites a mano. */}}

# Live coding: compensación y robustez

En esta sesión la coreografía aprende a **deshacer** y a **resistir**. Al
terminar, una transferencia a una cuenta que la red rechaza termina
`COMPENSATED` con el dinero de vuelta en la cuenta origen, y los mensajes
repetidos o imposibles de procesar ya no rompen nada:

1. `transfers` deja de publicar directo en Kafka: guarda cada evento en la
   tabla **outbox** dentro de la misma transacción, y un relevo lo publica.
2. Si red-pagos rechaza el crédito, `transfers` pasa a `COMPENSATING` y publica
   `CreditRejected`.
3. `accounts` reacciona: libera la reserva (C1) y publica `ReservationReleased`.
4. `transfers` cierra la compensación: `COMPENSATED`.
5. `accounts` recuerda en Redis los mensajes ya procesados y descarta los
   repetidos.
6. Los dos consumidores reintentan con espera y, si no hay caso, apartan el
   mensaje en su **DLQ**.

`accounts` ya publica con outbox y `transfers` ya descarta mensajes repetidos:
hoy se escribe cada mecanismo una vez, en el otro servicio. Los 20 pasos se
agrupan en seis bloques, y cada bloque termina con algo que se puede verificar.

<ArchifyDiagram id="saga-sesion-03/03-robustez-pasos.sequence" minHeight={{640}} />

| Bloque | Pasos | Servicio | Resultado visible |
|---|---|---|---|
| A | 1-2 | `transfers` | Los eventos salen del outbox, aunque Kafka se caiga |
| B | 3-4 | `transfers` | Crédito rechazado: `COMPENSATING` y `CreditRejected` |
| C | 5-9 | `accounts` | Reserva liberada y `ReservationReleased` |
| D | 10-13 | `transfers` | Estado `COMPENSATED` |
| E | 14-16 | `accounts` | Un mensaje repetido no reserva dos veces |
| F | 17-20 | ambos | Reintentos con espera y mensajes apartados en la DLQ |

## Bloque A · Outbox en `transfers`

Hoy `transfers` guarda la transferencia y publica en Kafka en el mismo
método: si Kafka no está, el `POST` falla o el evento se pierde. Con el outbox,
el evento es una fila más de la transacción y un relevo lo publica después.

### PASO 1 · Relevo del outbox

La tabla `outbox_event` ya existe. El relevo corre cada segundo, toma las filas
sin `published_at` en orden de creación, las publica con la clave
`transferId` y las marca. Si Kafka no responde, las filas siguen pendientes
para la próxima vuelta. `skipExecutionIf` evita que corra mientras la
aplicación arranca, antes de que existan los canales de Kafka.

{new(T, 'infrastructure/adapters/out/outbox/OutboxRelay.java')}

### PASO 2 · Publicar al outbox en lugar de a Kafka

El nuevo adaptador implementa el mismo puerto `TransferEventPublisher`: los
casos de uso no cambian. Como guarda en la transacción del caso de uso, la
transferencia y su evento se guardan juntos o no se guarda nada.

{new(T, 'infrastructure/adapters/out/outbox/OutboxTransferEventPublisher.java', upto=2, title_suffix=' · versión del PASO 2')}

{delete(T, 'infrastructure/adapters/out/kafka/KafkaTransferEventPublisher.java')} Su trabajo
ahora lo hace el relevo; si queda, Quarkus encuentra dos implementaciones del
puerto y no arranca.

:::info Verifica el bloque A
Ejecuta la petición **1** de `sesion-03.http`. El log de `transfers` muestra
`[OUTBOX] saved TransferRequested` y, menos de un segundo después,
`[OUTBOX] -> transfers.events`. La saga termina `COMPLETED`, como en la
sesión 2.

Ahora apaga Kafka con `docker stop saga-kafka` y repite la petición: responde
`202` igual. La fila espera en la tabla:

```bash
docker exec saga-postgres psql -U saga -d db_cr_transfers -c "select event_type, published_at from outbox_event"
```

`published_at` está vacío: el relevo espera la confirmación de Kafka. Con
`docker start saga-kafka`, en menos de un minuto la fila se publica y la saga
termina `COMPLETED`.
:::

## Bloque B · `transfers` rechaza y empieza a compensar

### PASO 3 · Nuevo evento: `CreditRejected`

El puerto suma un hecho más y el adaptador del outbox lo traduce al evento del
contrato.

{edit(T, 'application/port/out/TransferEventPublisher.java', highlight=[3])}

{edit(T, 'infrastructure/adapters/out/outbox/OutboxTransferEventPublisher.java', highlight=[3])}

### PASO 4 · Compensar cuando la red rechaza

Un rechazo de negocio (`422`) no se arregla reintentando: se compensa.
`onFailure(CreditRejectedException.class)` atrapa solo ese fallo; un timeout o
un error técnico siguen su camino. El cambio de estado y `CreditRejected` se
guardan en la misma transacción.

{edit(T, 'application/service/CreditTransferService.java', highlight=[4])}

:::info Verifica el bloque B
Ejecuta la petición **3** (`targetAccount` = `FAIL-002-1234567890`).
`GET /transfers/{{id}}` devuelve `COMPENSATING` y en `reason` el código
`ACCOUNT_NOT_FOUND`. En Kafka UI, `transfers.events` tiene `CreditRejected`.
`accounts` todavía no reacciona: `001-0001` sigue con `50.00` reservados.
:::

## Bloque C · `accounts` libera la reserva

### PASO 5 · Puerto de entrada `ReleaseReservationUseCase`

C1 es la compensación de T1: deshace la reserva sin borrar nada.

{new(C, 'application/port/in/ReleaseReservationUseCase.java')}

### PASO 6 · Nuevo evento: `ReservationReleased`

{edit(C, 'application/port/out/AccountEventPublisher.java', highlight=[6])}

{edit(C, 'infrastructure/adapters/out/outbox/OutboxAccountEventPublisher.java', highlight=[6])}

### PASO 7 · Caso de uso C1: liberar la reserva

Misma forma que confirmar el débito: buscar la reserva, aplicar las reglas
del dominio (`releaseReservation` y `release`), guardar y avisar, todo en una
transacción local.

{new(C, 'application/service/ReleaseReservationService.java')}

### PASO 8 · Nueva dirección en el bus

{edit(C, 'infrastructure/adapters/in/eventbus/AccountEventBusAdapter.java', highlight=[8])}

### PASO 9 · Reaccionar a `CreditRejected`

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', upto=9, highlight=[9], title_suffix=' · versión del PASO 9')}

:::info Verifica el bloque C
Ejecuta otra vez la petición **3**. El log de `accounts` muestra
`[EVENTBUS] accounts.release-reservation` y en `accounts.events` aparece
`ReservationReleased`: los `50.00` de esta transferencia vuelven al disponible.
La transferencia sigue `COMPENSATING`.

Los `50.00` de la prueba del bloque B siguen reservados: `accounts` leyó ese
`CreditRejected` cuando todavía no tenía el `case`, y Kafka no vuelve a
entregar un mensaje ya confirmado.
:::

## Bloque D · `transfers` cierra la compensación

### PASO 10 · Puerto de entrada `FinishCompensationUseCase`

{new(T, 'application/port/in/FinishCompensationUseCase.java')}

### PASO 11 · Caso de uso: compensación terminada

{new(T, 'application/service/FinishCompensationService.java')}

### PASO 12 · Nueva dirección en el bus

{edit(T, 'infrastructure/adapters/in/eventbus/TransferEventBusAdapter.java', highlight=[12])}

### PASO 13 · Reaccionar a `ReservationReleased`

{edit(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', upto=13, highlight=[13], title_suffix=' · versión del PASO 13')}

:::info Verifica el bloque D
Repite la petición **3**. Esta vez `GET /transfers/{{id}}` devuelve
`COMPENSATED` y el log de `transfers` termina con `[SAGA] Transfer …
COMPENSATED`. El ciclo completo tarda un par de segundos y el saldo de
`001-0001` queda igual que antes de la petición.
:::

## Bloque E · Idempotencia en `accounts`

Kafka entrega cada mensaje **al menos una vez**: después de un reinicio, o si el
relevo falla justo antes de marcar la fila, un evento puede llegar dos veces.
Un `TransferRequested` repetido reservaría el monto otra vez.

### PASO 14 · Puerto de salida `IdempotencyStore`

{new(C, 'application/port/out/IdempotencyStore.java')}

### PASO 15 · Adaptador Redis

Una clave por `messageId`, con tiempo de vida: Redis olvida solo los mensajes
viejos.

{new(C, 'infrastructure/adapters/out/redis/RedisIdempotencyStore.java')}

### PASO 16 · Consumidor idempotente

El procesamiento se arma por capas: la reacción al evento y, alrededor, la
idempotencia. El mensaje se marca **después** de procesarlo: si el proceso
falla, no queda marcado y se puede reintentar.

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', upto=16, highlight=[16], title_suffix=' · versión del PASO 16')}

:::info Verifica el bloque E
Ejecuta la petición **1**. En Kafka UI abre `transfers.events`, copia la clave
y el valor del último `TransferRequested` y publícalo otra vez con
**Produce Message**, sin cambiar el `messageId`. El log de `accounts` dice
`[IDEMPOTENCY] Duplicate TransferRequested skipped` y el saldo no cambia. En
Redis Commander está la clave `accounts:processed:<messageId>`.
:::

## Bloque F · Reintentos y DLQ

Un mensaje que falla no debe trabar el consumidor ni perderse. Primero se
reintenta con espera creciente; si sigue fallando, se aparta en un tópico de
mensajes fallidos (**DLQ**) para revisarlo a mano.

### PASO 17 · Reintentos en `accounts`

`retry().withBackOff(...)` espera cada vez más entre intentos y vuelve a suscribirse al procesamiento: envía otra vez
el comando por el bus. Va **dentro** de la idempotencia: un mensaje se marca
como procesado solo cuando un intento termina bien.

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', highlight=[17])}

### PASO 18 · DLQ de `transfers.events`

`failure-strategy=dead-letter-queue` reemplaza a `ignore`.

{drop(C, 'mp.messaging.incoming.transfers-events.failure-strategy=ignore')}

{props(C, '# -- SESION 3 - PASO 18', None, '')}

### PASO 19 · Reintentos en `transfers`

{edit(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', highlight=[19])}

### PASO 20 · DLQ de `accounts.events`

{drop(T, 'mp.messaging.incoming.accounts-events.failure-strategy=ignore')}

{props(T, '# -- SESION 3 - PASO 20', None, '')}

:::info Verifica el bloque F
En Kafka UI publica en `accounts.events` un evento de una transferencia que no
existe, con clave `no-existe-1`:

```json
{{"type":"FundsReserved","messageId":"dlq-demo-1","transferId":"no-existe-1","sourceAccount":"001-0001","amount":10}}
```

El log de `transfers` muestra cuatro veces
`[KAFKA] FundsReserved failed, retrying`, cada vez con más espera entre
intentos. Después el mensaje aparece en `accounts.events.dlq`, con la
causa en la cabecera `dead-letter-reason`, y el consumidor sigue con el
siguiente mensaje.
:::

## Verificación final

| Qué | Dónde | Esperado |
|---|---|---|
| Camino feliz | `GET /transfers/{{id}}` | `COMPLETED`, eventos publicados desde el outbox |
| Crédito rechazado | `GET /transfers/{{id}}` | `COMPENSATED` con `reason` `ACCOUNT_NOT_FOUND` |
| Saldo origen | `GET /accounts/001-0001` | La petición **3** no cambia el saldo: la reserva se liberó |
| Kafka caído | `POST /transfers` | `202`; el evento sale cuando Kafka vuelve |
| Mensaje repetido | Log de `accounts` | `[IDEMPOTENCY] Duplicate ... skipped`, saldo sin cambio |
| Mensaje imposible | Kafka UI | Cuatro intentos y el mensaje en la `.dlq` |

## Lo que todavía falta

Ejecuta la petición **4** (`targetAccount` = `SLOW-002-1234567890`). El primer
intento termina en timeout, pero red-pagos ya registró el crédito. El reintento
manda la misma clave (`transferId`), red-pagos devuelve el crédito ya hecho y la
saga termina `COMPLETED`. Reintentar funciona porque la red es idempotente.

Ahora la petición **5**: `001-0003` tiene `50.00` y pide `500.00`. `accounts`
reintenta una regla de negocio que nunca va a cambiar, aparta el mensaje en
`transfers.events.dlq` y nadie avisa a `transfers`: la transferencia se queda en
`INITIATED`.

| Problema que se ve hoy | Lo resuelve |
|---|---|
| Para saber en qué va una transferencia hay que leer los logs de dos servicios | Sesión 4: orquestador con máquina de estados explícita |
| Sin saldo suficiente, la saga no termina y se reintenta una regla de negocio | Sesiones 4 y 5: el orquestador falla la saga de forma explícita |
| Si la red no responde en ningún intento, la saga queda a medias | Sesión 5: timeouts por paso y recuperación |
| Los mensajes de la DLQ se revisan a mano | Sesión 6: fallos y observabilidad |

## Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| `Ambiguous dependencies for type TransferEventPublisher` | Quedan dos implementaciones del puerto | Borra `KafkaTransferEventPublisher` (PASO 2) |
| `SRMSG00019: Unable to connect an emitter` en el primer segundo | El relevo corrió antes de que existieran los canales | Agrega `skipExecutionIf = Scheduled.ApplicationNotRunning.class` (PASO 1.2) |
| La transferencia se queda en `COMPENSATING` | `accounts` no reacciona a `CreditRejected` o `transfers` no reacciona a `ReservationReleased` | Revisa los PASOS 9 y 13 |
| El duplicado se procesa dos veces | El valor publicado tiene otro `messageId` | Copia el valor completo del mensaje original |
| `Connection refused` a `localhost:6379` | Redis no está arriba o el puerto está ocupado | `docker compose ps`; ver "Puertos ocupados" en el README de saga-infra |
| La DLQ sigue vacía | Los reintentos siguen corriendo, o quedó `failure-strategy=ignore` | Espera unos 10 segundos; revisa los PASOS 18 y 20 |
'''

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding='utf-8', newline='\n')
print('wrote', OUT.relative_to(ROOT))
