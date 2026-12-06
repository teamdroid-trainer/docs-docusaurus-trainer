"""Generates the live-coding guide of session 2 from the `session2` branches.

    python .claude/skills/saga-live-coding/sessions/sesion-02.py <backend-root>

Writes docs/backend-java-quarkus/10-saga-sesion-02/03-live-coding-coreografia.mdx.
Edit the narrative here, never the generated page.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import livecode as L  # noqa: E402

BACKEND = sys.argv[1]
BRANCH = 'session2'
ROOT = HERE.parents[3]
OUT = ROOT / 'docs/backend-java-quarkus/10-saga-sesion-02/03-live-coding-coreografia.mdx'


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


T = 'transfers'
C = 'accounts'

page = f'''---
id: s02-live-coding-coreografia
title: "3. Live coding: coreografía, camino feliz"
sidebar_label: "3. Live coding: coreografía"
description: "Guía paso a paso de la sesión 2: 24 pasos numerados para conectar accounts y transfers con eventos de Kafka y el bus interno de Vert.x."
---

{{/* Página generada por .claude/skills/saga-live-coding/sessions/sesion-02.py. No la edites a mano. */}}

# Live coding: coreografía, camino feliz

En esta sesión se programa la **coreografía del camino feliz**: `transfers` y
`accounts` coordinan una transferencia solo con eventos de Kafka, sin que
ningún servicio le dé órdenes al otro. Al terminar, un `POST /transfers`
recorre la saga completa:

1. `transfers` guarda la transferencia y publica `TransferRequested`.
2. `accounts` reserva el saldo de la cuenta origen y publica `FundsReserved`.
3. `transfers` acredita el destino en `red-pagos` y publica `TransferCredited`.
4. `accounts` confirma el débito y publica `DebitConfirmed`.
5. `transfers` marca la transferencia como `COMPLETED`.

Dentro de cada servicio, el consumidor de Kafka no llama al caso de uso: le
envía un comando por el bus interno de Vert.x y el caso de uso responde por la
misma vía. Los 24 pasos se agrupan en cinco bloques, uno por cada salto de la
saga, y cada bloque termina con algo que se puede verificar.

<ArchifyDiagram id="saga-sesion-02/03-coreografia-pasos.sequence" minHeight={{620}} />

| Bloque | Pasos | Servicio | Resultado visible |
|---|---|---|---|
| A | 1-4 | `transfers` | `TransferRequested` en `transfers.events` |
| B | 5-11 | `accounts` | Saldo reservado y `FundsReserved` en `accounts.events` |
| C | 12-16 | `transfers` | Estado `CREDITED` y `TransferCredited` |
| D | 17-20 | `accounts` | Débito confirmado y `DebitConfirmed` |
| E | 21-24 | `transfers` | Estado `COMPLETED` |

## Bloque A · `transfers` publica `TransferRequested`

Hoy `POST /transfers` guarda la transferencia en `INITIATED` y no pasa
nada más. Al terminar el bloque, el mismo POST deja un evento en Kafka.

### PASO 1 · Canal de salida

Un **canal** es el nombre que usa el código (`transfers-events`); la
configuración lo liga al **tópico** real (`transfers.events`). El
serializador convierte el record a JSON.

{props(T, '# -- SESION 2 - PASO 1', '# -- SESION 2 - PASO 12', '')}

:::note Aviso `SRMSG00207` al arrancar
Mientras un canal configurado todavía no tiene en el código quien lo
produce o lo consume, Quarkus avisa con `SRMSG00207` (componentes sin
conectar), a veces junto a `SRMSG00208` (*has no downstreams*). Es un `WARN`,
no un error: el servicio arranca igual. Lo verás en los PASOS 1-2, 5-10 y
12-15; desaparece en los PASOS 3, 11 y 16, cuando escribes el código del canal.
:::

### PASO 2 · Puerto de salida `TransferEventPublisher`

La aplicación dice *qué pasó*, no *cómo se publica*. Declaramos los dos
hechos que publica este servicio en la saga.

{new(T, 'application/port/out/TransferEventPublisher.java')}

### PASO 3 · Adaptador Kafka del puerto

`MutinyEmitter` envía y devuelve un `Uni` que termina cuando Kafka confirma.
La clave del mensaje es el `transferId`: todos los eventos de una
transferencia caen en la misma partición y llegan en orden.

{new(T, 'infrastructure/adapters/out/kafka/KafkaTransferEventPublisher.java')}

### PASO 4 · Publicar al iniciar la transferencia

`InitiateTransferService` ya existe. Dos cambios: inyectar el puerto (4.1)
y publicar después de guardar (4.2).

{edit(T, 'application/service/InitiateTransferService.java', highlight=[4])}

:::info Verifica el bloque A
Ejecuta la petición **2** de `sesion-02.http`. La respuesta es `202` con
estado `INITIATED`. En Kafka UI, `transfers.events` muestra un mensaje
con clave `transferId` y `"type":"TransferRequested"`. Nadie lo
consume todavía: la transferencia se queda en `INITIATED`.
:::

## Bloque B · `accounts` reserva los fondos

`accounts-service` empieza a escuchar `transfers.events`. Nadie le da
órdenes: ve el evento y decide reservar.

### PASO 5 · Canales Kafka de `accounts`

`auto.offset.reset=earliest` hace que, al arrancar por primera vez, el grupo
lea los eventos que ya estaban en el tópico: la transferencia del bloque A se
procesa apenas termines este bloque.

{props(C, '# -- SESION 2 - PASO 5', None, '')}

### PASO 6 · Puerto de salida `AccountEventPublisher`

{new(C, 'application/port/out/AccountEventPublisher.java')}

### PASO 7 · Adaptador Kafka del puerto

{new(C, 'infrastructure/adapters/out/kafka/KafkaAccountEventPublisher.java')}

### PASO 8 · Puerto de entrada `ReserveFundsUseCase`

El `Command` es un record anidado: viaja por el bus interno y no cambia.

{new(C, 'application/port/in/ReserveFundsUseCase.java')}

### PASO 9 · Caso de uso T1: reservar fondos

`@WithTransaction` hace que el nuevo saldo y la reserva se guarden juntos. Cada
operador de Mutiny es un paso de negocio: buscar, aplicar la regla, guardar,
avisar.

{new(C, 'application/service/ReserveFundsService.java')}

:::warning Doble escritura
El evento sale (9.5) antes del commit. Si el commit falla, Kafka ya tiene un
`FundsReserved` falso. Lo resuelve el patrón outbox en la sesión 3.
:::

### PASO 10 · Adaptador del bus interno

`@ConsumeEvent` registra un consumidor en una dirección del EventBus de
Vert.x. Quarkus registra solo el codec del `Command`. Por ahora, solo la
dirección de T1; la de T3 llega en el PASO 19.

{new(C, 'infrastructure/adapters/in/eventbus/AccountEventBusAdapter.java', upto=18, title_suffix=' · versión del PASO 10')}

### PASO 11 · Consumidor Kafka: la coreografía

El consumidor traduce el evento a un comando y lo envía por el bus con
`request`. El `switch` sobre la `sealed interface` del contrato deja claro a qué
eventos reacciona este servicio.

{new(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', upto=19, title_suffix=' · versión del PASO 11')}

:::info Verifica el bloque B
En el log de `accounts` aparecen `[KAFKA] <- transfers.events`,
`[EVENTBUS] accounts.reserve-funds` y `[KAFKA] -> accounts.events`.
`GET /accounts/001-0001` muestra disponible `900.00` y reservado `100.00`.
En Kafka UI, `accounts.events` tiene `FundsReserved`.
:::

## Bloque C · `transfers` acredita el destino

### PASO 12 · Canal de entrada `accounts.events`

{props(T, '# -- SESION 2 - PASO 12', None, '')}

### PASO 13 · Puerto de entrada `CreditTransferUseCase`

{new(T, 'application/port/in/CreditTransferUseCase.java')}

### PASO 14 · Caso de uso T2: acreditar en red-pagos

Sin `@WithTransaction`: la llamada a la red es lenta y externa, y no queremos
una transacción de base abierta mientras tanto. Cada `save` abre y cierra la
suya.

{new(T, 'application/service/CreditTransferService.java')}

### PASO 15 · Adaptador del bus interno

{new(T, 'infrastructure/adapters/in/eventbus/TransferEventBusAdapter.java', upto=22, title_suffix=' · versión del PASO 15')}

### PASO 16 · Consumidor Kafka de `accounts.events`

{new(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', upto=23, title_suffix=' · versión del PASO 16')}

:::info Verifica el bloque C
La transferencia pasa a `CREDITED` con `networkReference` (`RP-…`). El log de
red-pagos muestra el crédito y `transfers.events` tiene
`TransferCredited`. El saldo reservado sigue en `100.00`: falta T3.
:::

## Bloque D · `accounts` confirma el débito

### PASO 17 · Puerto de entrada `ConfirmDebitUseCase`

{new(C, 'application/port/in/ConfirmDebitUseCase.java')}

### PASO 18 · Caso de uso T3: confirmar el débito

{new(C, 'application/service/ConfirmDebitService.java')}

### PASO 19 · Nueva dirección en el bus

El adaptador del PASO 10 escucha una segunda dirección: la de T3.

{edit(C, 'infrastructure/adapters/in/eventbus/AccountEventBusAdapter.java', highlight=[19])}

### PASO 20 · Reaccionar a `TransferCredited`

El consumidor del PASO 11 reacciona a un segundo evento: un `case` más.

{edit(C, 'infrastructure/adapters/in/kafka/TransferEventsConsumer.java', highlight=[20])}

:::info Verifica el bloque D
`GET /accounts/001-0001`: disponible `900.00`, reservado `0.00`. En
`accounts.events` aparece `DebitConfirmed`.
:::

## Bloque E · `transfers` cierra la saga

### PASO 21 · Puerto de entrada `CompleteTransferUseCase`

{new(T, 'application/port/in/CompleteTransferUseCase.java')}

### PASO 22 · Caso de uso: completar

{new(T, 'application/service/CompleteTransferService.java')}

### PASO 23 · Nueva dirección en el bus

{edit(T, 'infrastructure/adapters/in/eventbus/TransferEventBusAdapter.java', highlight=[23])}

### PASO 24 · Reaccionar a `DebitConfirmed`

{edit(T, 'infrastructure/adapters/in/kafka/AccountEventsConsumer.java', highlight=[24])}

:::info Verifica el bloque E
`GET /transfers/{{id}}` devuelve `COMPLETED`. El log de `transfers`
termina con `[SAGA] Transfer … COMPLETED`.
:::

## Verificación final

| Qué | Dónde | Esperado |
|---|---|---|
| Estado de la saga | `GET /transfers/{{id}}` | `COMPLETED` con `networkReference` |
| Saldo origen | `GET /accounts/001-0001` | disponible `900.00`, reservado `0.00` |
| `transfers.events` | Kafka UI | `TransferRequested`, `TransferCredited` con la misma clave |
| `accounts.events` | Kafka UI | `FundsReserved`, `DebitConfirmed` con la misma clave |
| Coreografía | Logs | Ningún servicio llama al otro: solo eventos |

## Lo que todavía falta

Ejecuta la petición **3** (`targetAccount` = `FAIL-002-1234567890`, cuenta inexistente). red-pagos responde
`422` en el PASO 14.3, el mensaje se marca fallido y se salta
(`failure-strategy=ignore`). La transferencia se queda en
`FUNDS_RESERVED` y los `50.00` reservados no vuelven nunca.

| Problema que se ve hoy | Lo resuelve en la sesión 3 |
|---|---|
| Nadie libera la reserva cuando la red rechaza | Compensación: `CreditRejected` y `releaseReservation` |
| El evento sale antes del commit | Outbox |
| Un mensaje repetido reservaría dos veces | Idempotencia con Redis |
| Un mensaje que falla se pierde | Reintentos y DLQ |

## Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| `WARN SRMSG00207` o `SRMSG00208` al arrancar | Un canal configurado aún no tiene emisor o consumidor en el código | Es normal en los PASOS 1-2, 5-10 y 12-15; desaparece en los PASOS 3, 11 y 16 |
| `SRMSG00072: Unknown channel` al arrancar | Falta el bloque de `application.properties` del canal | Revisa los PASOS 1, 5 y 12 |
| `No message codec for type` | El `Command` no es el tipo de un método `@ConsumeEvent` | El parámetro del método del PASO 10, 15, 19 o 23 debe ser ese `Command` |
| `No handlers for address` | El consumidor envía a una dirección que nadie escucha | Usa las constantes del adaptador, no texto repetido |
| El evento no llega a `accounts` | El consumidor se unió después y sin `earliest` | Revisa `auto.offset.reset=earliest` (PASO 5.1) |
| `Connection refused` a `localhost:9092` | Kafka no está arriba o el puerto está ocupado | `docker compose ps`; ver "Puertos ocupados" en el README de saga-infra |
'''

OUT.write_text(page, encoding='utf-8', newline='\n')
print('wrote', OUT.relative_to(ROOT))
