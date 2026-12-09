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


def c(alias, rel, ref=None, **kw):
    return L.code(BACKEND, alias, rel, ref or BRANCH, **kw)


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
description: "Guía paso a paso de la sesión 3: 27 pasos para compensar un crédito rechazado, fallar la saga cuando no hay saldo, ignorar mensajes repetidos, apartar en una DLQ los que no se pueden procesar y publicar con outbox."
---

{{/* Página generada por .claude/skills/saga-live-coding/sessions/sesion-03.py. No la edites a mano. */}}

# Live coding: compensación y robustez

En esta sesión la coreografía aprende a **deshacer** y a **resistir**. Al
terminar, una transferencia que la red rechaza termina `COMPENSATED` con el
dinero de vuelta en la cuenta origen, una transferencia sin saldo termina
`FAILED`, y los mensajes repetidos o imposibles de procesar ya no rompen nada:

1. Si red-pagos rechaza el crédito, `transfers` pasa a `COMPENSATING` y publica
   `CreditRejected`.
2. `accounts` reacciona: libera la reserva (C1) y publica `ReservationReleased`.
3. `transfers` cierra la compensación: `COMPENSATED`.
4. Si `accounts` no puede reservar (no hay saldo o la cuenta no existe), publica
   `FundsRejected` en lugar de fallar.
5. `transfers` deja la transferencia en `FAILED`: todavía no se movió dinero, no
   hay nada que compensar.
6. `accounts` recuerda en Redis los mensajes ya procesados y descarta los
   repetidos.
7. Los dos consumidores reintentan con espera y, si no hay caso, apartan el
   mensaje en su **DLQ**.
8. Los dos servicios dejan de publicar directo en Kafka: guardan cada evento
   en la tabla **outbox** dentro de la misma transacción, y un relevo lo
   publica. El adaptador de Kafka queda en el proyecto, deprecado.

`transfers` ya descarta mensajes repetidos y `accounts` ya tiene la tabla y el
relevo del outbox: hoy se completa cada mecanismo donde falta. Los 27 pasos se
agrupan en ocho bloques, y cada bloque termina con algo que se puede verificar.

<ArchifyDiagram id="saga-sesion-03/03-robustez-pasos.sequence" minHeight={{880}} />

| Bloque | Pasos | Servicio | Resultado visible |
|---|---|---|---|
| A | 1-2 | `transfers` | Crédito rechazado: `COMPENSATING` y `CreditRejected` |
| B | 3-7 | `accounts` | Reserva liberada y `ReservationReleased` |
| C | 8-11 | `transfers` | Estado `COMPENSATED` |
| D | 12-13 | `accounts` | Sin saldo: `FundsRejected` y el saldo intacto |
| E | 14-17 | `transfers` | Estado `FAILED` con el motivo del rechazo |
| F | 18-20 | `accounts` | Un mensaje repetido no reserva dos veces |
| G | 21-24 | ambos | Reintentos con espera y mensajes apartados en la DLQ |
| H | 25-27 | ambos | Los eventos salen del outbox, aunque Kafka se caiga |

`POST /transfers` espera a que la saga termine y responde `200` con el estado
final. Si en 30 segundos no termina, responde `202` con el estado inicial y el
avance se consulta con `GET /transfers/{{id}}`. Mientras falten bloques, varias
sagas no llegan a un estado final: esa respuesta tarda los 30 segundos.

## Bloque A · `transfers` rechaza y empieza a compensar

### PASO 1 · Nuevo evento: `CreditRejected`

El puerto suma un hecho más y el adaptador de Kafka lo traduce al evento del
contrato.

{edit(T, 'application/port/out/TransferEventPublisher.java', highlight=[1])}

{edit(T, 'infrastructure/adapters/out/kafka/KafkaTransferEventPublisher.java', upto=1, highlight=[1])}

### PASO 2 · Compensar cuando la red rechaza

Un rechazo de negocio (`422`) no se arregla reintentando: se compensa.
`onFailure(CreditRejectedException.class)` atrapa solo ese fallo; un timeout o
un error técnico siguen su camino. El cambio de estado y `CreditRejected` se
guardan en la misma transacción.

{edit(T, 'application/service/CreditTransferService.java', highlight=[2])}

:::info Verifica el bloque A
Ejecuta la petición **3** (`targetAccount` = `FAIL-002-1234567890`).
`GET /transfers/{{id}}` devuelve `COMPENSATING` y en `reason` el código
`ACCOUNT_NOT_FOUND`. En Kafka UI, `transfers.events` tiene `CreditRejected`.
`accounts` todavía no reacciona: `001-0001` sigue con `50.00` reservados.
:::

## Bloque B · `accounts` libera la reserva

### PASO 3 · Puerto de entrada `ReleaseReservationUseCase`

C1 es la compensación de T1: deshace la reserva sin borrar nada.

{new(C, 'application/port/in/ReleaseReservationUseCase.java')}

### PASO 4 · Nuevo evento: `ReservationReleased`

{edit(C, 'application/port/out/AccountEventPublisher.java', upto=4, highlight=[4], title_suffix=' · versión del PASO 4')}

{edit(C, 'infrastructure/adapters/out/kafka/KafkaAccountEventPublisher.java', upto=4, highlight=[4], title_suffix=' · versión del PASO 4')}

### PASO 5 · Caso de uso C1: liberar la reserva

Misma forma que confirmar el débito: buscar la reserva, aplicar las reglas
del dominio (`releaseReservation` y `release`), guardar y avisar, todo en una
transacción local.

{new(C, 'application/service/ReleaseReservationService.java')}

### PASO 6 · Nueva dirección en el bus

{edit(C, 'infrastructure/adapters/in/eventbus/AccountEventBusAdapter.java', highlight=[6])}

### PASO 7 · Reaccionar a `CreditRejected`

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', upto=7, highlight=[7], title_suffix=' · versión del PASO 7')}

:::info Verifica el bloque B
Ejecuta otra vez la petición **3**. El log de `accounts` muestra
`[EVENTBUS] accounts.release-reservation` y en `accounts.events` aparece
`ReservationReleased`: los `50.00` de esta transferencia vuelven al disponible.
La transferencia sigue `COMPENSATING`.

Los `50.00` de la prueba del bloque A siguen reservados: `accounts` leyó ese
`CreditRejected` cuando todavía no tenía el `case`, y Kafka no vuelve a
entregar un mensaje ya confirmado.
:::

## Bloque C · `transfers` cierra la compensación

### PASO 8 · Puerto de entrada `FinishCompensationUseCase`

{new(T, 'application/port/in/FinishCompensationUseCase.java')}

### PASO 9 · Caso de uso: compensación terminada

{new(T, 'application/service/FinishCompensationService.java')}

### PASO 10 · Nueva dirección en el bus

{edit(T, 'infrastructure/adapters/in/eventbus/TransferEventBusAdapter.java', upto=10, highlight=[10], title_suffix=' · versión del PASO 10')}

### PASO 11 · Reaccionar a `ReservationReleased`

{edit(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', upto=11, highlight=[11], title_suffix=' · versión del PASO 11')}

:::info Verifica el bloque C
Repite la petición **3**. Esta vez `GET /transfers/{{id}}` devuelve
`COMPENSATED` y el log de `transfers` termina con `[SAGA] Transfer …
COMPENSATED`. El ciclo completo tarda un par de segundos y el saldo de
`001-0001` queda igual que antes de la petición.
:::

## Bloque D · `accounts` rechaza la reserva

Hoy, si `001-0003` (saldo `50.00`) pide `500.00`, `account.reserve` lanza
`InsufficientFundsException`, el mensaje falla y nadie avisa a `transfers`. Sin
saldo o sin cuenta no es un error técnico: es una respuesta del negocio y la
saga tiene que enterarse. Las excepciones de negocio de `accounts` ya heredan
de `BusinessRuleException`.

### PASO 12 · Nuevo evento: `FundsRejected`

El rechazo no tiene reserva: el evento lleva la transferencia, la cuenta, el
monto y el motivo.

{edit(C, 'application/port/out/AccountEventPublisher.java', highlight=[12])}

{edit(C, 'infrastructure/adapters/out/kafka/KafkaAccountEventPublisher.java', upto=12, highlight=[12], title_suffix=' · versión del PASO 12')}

### PASO 13 · Rechazar en lugar de fallar

`onFailure(BusinessRuleException.class)` atrapa solo las reglas de negocio. En
ese punto no se guardó nada: se publica `FundsRejected` y el caso de uso
termina bien, sin reserva.

{edit(C, 'application/service/ReserveFundsService.java', highlight=[13])}

:::info Verifica el bloque D
Ejecuta la petición **4** (`001-0003` pide `500.00`). El log de `accounts`
muestra `[OUTBOX] saved FundsRejected` y en `accounts.events` aparece
`FundsRejected` con el motivo `Insufficient funds in account 001-0003`. El
saldo de `001-0003` sigue en `50.00` disponible y `0.00` reservado.
`transfers` todavía no reacciona: la transferencia sigue `INITIATED`.
:::

## Bloque E · `transfers` marca la saga `FAILED`

### PASO 14 · Puerto de entrada `FailTransferUseCase`

{new(T, 'application/port/in/FailTransferUseCase.java')}

### PASO 15 · Caso de uso: la saga falló

No hay nada que compensar: `accounts` no reservó. La regla del dominio
`fail` acepta cualquier estado no final.

{new(T, 'application/service/FailTransferService.java')}

### PASO 16 · Nueva dirección en el bus

{edit(T, 'infrastructure/adapters/in/eventbus/TransferEventBusAdapter.java', highlight=[16])}

### PASO 17 · Reaccionar a `FundsRejected`

{edit(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', upto=17, highlight=[17], title_suffix=' · versión del PASO 17')}

:::info Verifica el bloque E
Repite la petición **4**. `GET /transfers/{{id}}` devuelve `FAILED` y en
`reason` el motivo que mandó `accounts`. El log de `transfers` termina con
`[SAGA] Transfer … FAILED`.
:::

## Bloque F · Idempotencia en `accounts`

Kafka entrega cada mensaje **al menos una vez**: después de un reinicio, o si
un productor reintenta, un evento puede llegar dos veces. Un
`TransferRequested` repetido reservaría el monto otra vez.

### PASO 18 · Puerto de salida `IdempotencyStore`

{new(C, 'application/port/out/IdempotencyStore.java')}

### PASO 19 · Adaptador Redis

Una clave por `messageId`, con tiempo de vida: Redis olvida solo los mensajes
viejos.

{new(C, 'infrastructure/adapters/out/redis/RedisIdempotencyStore.java')}

### PASO 20 · Consumidor idempotente

El procesamiento se arma por capas: la reacción al evento y, alrededor, la
idempotencia. El mensaje se marca **después** de procesarlo: si el proceso
falla, no queda marcado y se puede reintentar.

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', upto=20, highlight=[20], title_suffix=' · versión del PASO 20')}

:::info Verifica el bloque F
Ejecuta la petición **1**. En Kafka UI abre `transfers.events`, copia la clave
y el valor del último `TransferRequested` y publícalo otra vez con
**Produce Message**, sin cambiar el `messageId`. El log de `accounts` dice
`[IDEMPOTENCY] Duplicate TransferRequested skipped` y el saldo no cambia. En
Redis Commander está la clave `accounts:processed:<messageId>`.
:::

## Bloque G · Reintentos y DLQ

Un mensaje que falla no debe trabar el consumidor ni perderse. Primero se
reintenta con espera creciente; si sigue fallando, se aparta en un tópico de
mensajes fallidos (**DLQ**) para revisarlo a mano. Las reglas de negocio ya
no llegan hasta aquí: se rechazan en el bloque D.

### PASO 21 · Reintentos en `accounts`

`retry().withBackOff(...)` espera cada vez más entre intentos y vuelve a suscribirse al procesamiento: envía otra vez
el comando por el bus. Va **dentro** de la idempotencia: un mensaje se marca
como procesado solo cuando un intento termina bien.

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', highlight=[21])}

### PASO 22 · DLQ de `transfers.events`

`failure-strategy=dead-letter-queue` reemplaza a `ignore`.

{drop(C, 'mp.messaging.incoming.transfers-events.failure-strategy=ignore')}

{props(C, '# -- SESION 3 - PASO 22', None, '')}

### PASO 23 · Reintentos en `transfers`

{edit(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', highlight=[23])}

### PASO 24 · DLQ de `accounts.events`

{drop(T, 'mp.messaging.incoming.accounts-events.failure-strategy=ignore')}

{props(T, '# -- SESION 3 - PASO 24', None, '')}

:::info Verifica el bloque G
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

Del otro lado, publica en `transfers.events` un crédito de una transferencia
sin reserva, con clave `no-existe-2`:

```json
{{"type":"TransferCredited","messageId":"dlq-demo-2","transferId":"no-existe-2","networkReference":"RP-demo"}}
```

`accounts` reintenta `No reservation for transfer no-existe-2` y aparta el
mensaje en `transfers.events.dlq`.
:::

## Bloque H · Outbox en `transfers` y `accounts`

Hoy cada servicio guarda su cambio y publica en Kafka en el mismo método: si Kafka no está, el `POST` falla o el evento se pierde. Con el outbox,
el evento es una fila más de la transacción y un relevo lo publica después.

### PASO 25 · Relevo del outbox

La tabla `outbox_event` ya existe. El relevo corre cada segundo, toma las filas
sin `published_at` en orden de creación, las publica con la clave
`transferId` y las marca. Si Kafka no responde, las filas siguen pendientes
para la próxima vuelta. `skipExecutionIf` evita que corra mientras la
aplicación arranca, antes de que existan los canales de Kafka.

{new(T, 'infrastructure/adapters/out/outbox/OutboxRelay.java')}

### PASO 26 · Publicar al outbox en lugar de a Kafka

El nuevo adaptador implementa el mismo puerto `TransferEventPublisher`, con los
tres eventos: los casos de uso no cambian. Como guarda en la transacción del
caso de uso, la transferencia y su evento se guardan juntos o no se guarda
nada.

{new(T, 'infrastructure/adapters/out/outbox/OutboxTransferEventPublisher.java')}

El adaptador de Kafka no se borra: queda en el proyecto para comparar cómo se
publicaba antes y cómo se publica ahora. `@Deprecated` avisa que ya no se usa y
`@Alternative` lo deja fuera de la inyección; sin esa anotación, Quarkus
encuentra dos implementaciones del puerto y no arranca.

{edit(T, 'infrastructure/adapters/out/kafka/KafkaTransferEventPublisher.java', highlight=[26])}

### PASO 27 · `accounts` también publica al outbox

La tabla `outbox_event` y el relevo de `accounts` ya existen: falta el
adaptador. Es el mismo del PASO 26, con los cuatro eventos de `accounts`.

{new(C, 'infrastructure/adapters/out/outbox/OutboxAccountEventPublisher.java')}

Igual que en `transfers`, el adaptador de Kafka se depreca en lugar de
borrarse.

{edit(C, 'infrastructure/adapters/out/kafka/KafkaAccountEventPublisher.java', highlight=[27])}

:::info Verifica el bloque H
Ejecuta la petición **1**. El log de `transfers` muestra
`[OUTBOX] saved TransferRequested` y, menos de un segundo después,
`[OUTBOX] -> transfers.events`; el de `accounts`, `[OUTBOX] saved FundsReserved`
y `[OUTBOX] -> accounts.events`. La saga termina `COMPLETED`, como antes.

Ahora apaga Kafka con `docker stop saga-kafka` y repite la petición: a los 30
segundos responde `202` con `INITIATED`, sin error. La fila espera en la tabla:

```bash
docker exec saga-postgres psql -U saga -d db_cr_transfers -c "select event_type, published_at from outbox_event"
```

`published_at` está vacío: el relevo espera la confirmación de Kafka. Con
`docker start saga-kafka`, en menos de un minuto la fila se publica y la saga
termina `COMPLETED`.
:::

## Verificación final

| Qué | Dónde | Esperado |
|---|---|---|
| Camino feliz | `GET /transfers/{{id}}` | `COMPLETED`, eventos publicados desde el outbox |
| Crédito rechazado | `GET /transfers/{{id}}` | `COMPENSATED` con `reason` `ACCOUNT_NOT_FOUND` |
| Saldo origen | `GET /accounts/001-0001` | La petición **3** no cambia el saldo: la reserva se liberó |
| Sin saldo | `GET /transfers/{{id}}` | `FAILED` con `reason` `Insufficient funds ...`; `001-0003` sin cambios |
| Mensaje repetido | Log de `accounts` | `[IDEMPOTENCY] Duplicate ... skipped`, saldo sin cambio |
| Mensaje imposible | Kafka UI | Cuatro intentos y el mensaje en la `.dlq` |
| Kafka caído | `POST /transfers` | `202` a los 30 s; el evento sale cuando Kafka vuelve |

## Lo que todavía falta

Ejecuta la petición **5** (`targetAccount` = `SLOW-002-1234567890`). El primer
intento termina en timeout, pero red-pagos ya registró el crédito. El reintento
manda la misma clave (`transferId`), red-pagos devuelve el crédito ya hecho y la
saga termina `COMPLETED`. Reintentar funciona porque la red es idempotente.

Ahora detén `accounts` y ejecuta la petición **1**: la transferencia queda en
`INITIATED` y nadie mide cuánto lleva esperando. Cuando `accounts` vuelve, lee
el mensaje pendiente y la saga sigue; si no vuelve, nadie se entera.

| Problema que se ve hoy | Lo resuelve |
|---|---|
| Para saber en qué va una transferencia hay que leer los logs de dos servicios | Sesión 4: orquestador con máquina de estados explícita |
| Si un servicio no responde, la saga espera sin límite y nadie lo nota | Sesión 5: timeouts por paso y recuperación |
| Los mensajes de la DLQ se revisan a mano | Sesión 6: fallos y observabilidad |

## Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| La transferencia se queda en `COMPENSATING` | `accounts` no reacciona a `CreditRejected` o `transfers` no reacciona a `ReservationReleased` | Revisa los PASOS 7 y 11 |
| Sin saldo, la transferencia se queda en `INITIATED` | `accounts` no rechaza la reserva o `transfers` no reacciona a `FundsRejected` | Revisa los PASOS 13 y 17 |
| El duplicado se procesa dos veces | El valor publicado tiene otro `messageId` | Copia el valor completo del mensaje original |
| `Connection refused` a `localhost:6379` | Redis no está arriba o el puerto está ocupado | `docker compose ps`; ver "Puertos ocupados" en el README de saga-infra |
| La DLQ sigue vacía | Los reintentos siguen corriendo, o quedó `failure-strategy=ignore` | Espera unos 10 segundos; revisa los PASOS 22 y 24 |
| `Ambiguous dependencies for type TransferEventPublisher` (o `AccountEventPublisher`) | El adaptador de Kafka sigue activo junto al outbox | Agrega `@Alternative` al adaptador de Kafka (PASOS 26.6 y 27.7) |
| `SRMSG00019: Unable to connect an emitter` en el primer segundo | El relevo corrió antes de que existieran los canales | Agrega `skipExecutionIf = Scheduled.ApplicationNotRunning.class` (PASO 25.2) |
'''

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding='utf-8', newline='\n')
print('wrote', OUT.relative_to(ROOT))
