"""Generates the live-coding guide of session 5 from the `session5` branches.

    python .claude/skills/saga-live-coding/sessions/sesion-05.py <backend-root>

Writes docs/backend-java-quarkus/13-saga-sesion-05/03-live-coding-compensacion-auditoria.mdx.
Edit the narrative here, never the generated page.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import livecode as L  # noqa: E402

BACKEND = sys.argv[1]
BRANCH = 'session5'
ROOT = HERE.parents[3]
OUT = ROOT / 'docs/backend-java-quarkus/13-saga-sesion-05/03-live-coding-compensacion-auditoria.mdx'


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


O = 'orchestrator'
T = 'transfers'
C = 'accounts'

CONSUMER = 'infrastructure/adapters/in/kafka/SagaCommandsConsumer.java'
REPLIES = 'infrastructure/adapters/in/kafka/SagaRepliesConsumer.java'

page = f'''---
id: s05-live-coding-compensacion-auditoria
title: "3. Live coding: compensación, robustez y auditoría"
sidebar_label: "3. Live coding"
description: "Guía paso a paso de la sesión 5: 11 pasos para que el orquestador deshaga en orden inverso, accounts ignore comandos repetidos y aparte en la DLQ los que fallan, y cada paso de la saga quede registrado en saga_step."
---

{{/* Página generada por .claude/skills/saga-live-coding/sessions/sesion-05.py. No la edites a mano. */}}

# Live coding: compensación, robustez y auditoría

Al final de la sesión 4 un rechazo dejaba la saga esperando para siempre. Hoy
el rechazo es una respuesta más, y el orquestador sabe volver atrás:

1. La red rechaza el crédito (`FAIL-`): `transfers` responde `CreditRejected`.
2. El orquestador pasa a `RELEASING_FUNDS` y manda `ReleaseFunds`: `accounts`
   devuelve la reserva al saldo disponible.
3. Con `FundsReleased` pasa a `COMPENSATING_TRANSFER` y manda
   `CompensateTransfer`: la transferencia queda `COMPENSATED`.
4. Sin saldo, `accounts` responde `FundsRejected`: no hay nada que deshacer y la
   saga termina en `FAILED`.

Después `accounts` se vuelve robusto: un comando repetido no se aplica dos
veces, y uno que falla siempre se aparta en `accounts.commands.dlq`. Al final,
cada comando y su respuesta quedan registrados en la tabla `saga_step`.

Los contratos ya traen los comandos y las respuestas nuevas, y el orquestador
ya tiene la tabla `saga_step`, su repositorio y `GET /sagas/{{transferId}}/steps`.
Los 11 pasos se agrupan en cuatro bloques, y cada bloque termina con algo que
se puede verificar.

<ArchifyDiagram id="saga-sesion-05/03-compensacion-pasos.sequence" minHeight={{760}} />

| Bloque | Pasos | Servicio | Resultado visible |
|---|---|---|---|
| A | 1-2 | `accounts`, `transfers` | Los rechazos llegan a `saga.replies`: `FundsRejected`, `CreditRejected` |
| B | 3-6 | `orchestrator` | `200` con `COMPENSATED` y con `FAILED` |
| C | 7-9 | `accounts` | Un comando repetido se ignora; uno imposible llega a `accounts.commands.dlq` |
| D | 10-11 | `orchestrator` | `GET /sagas/{{id}}/steps` muestra cada paso con sus dos JSON |

## Bloque A · Los participantes responden el rechazo y deshacen

### PASO 1 · `accounts`: rechazo y liberación

Si no hay saldo, `reserve` termina sin reserva y el resultado es `null`.
`onItem().ifNull()` cambia ese `null` por `FundsRejected`: el paso falló, pero
el orquestador se entera. `ReleaseFunds` usa el caso de uso de liberar la
reserva de la sesión 3.

{edit(C, CONSUMER, upto=1, highlight=[1], title_suffix=' · versión del PASO 1')}

### PASO 2 · `transfers`: rechazo, fallo y compensación

El mismo patrón para el crédito: si la red rechaza, `CreditRejected`. Los dos
comandos que deshacen llaman a los casos de uso de la sesión 3: dejar la
transferencia en `FAILED` con su motivo, o cerrarla en `COMPENSATED`.

{edit(T, CONSUMER, highlight=[2])}

:::info Verifica el bloque A
Reinicia `accounts` y `transfers` (siempre con `QUARKUS_PROFILE=orchestration`)
y ejecuta la petición **1** (`FAIL-`). El log de `transfers` muestra
`[KAFKA] -> saga.replies CreditRejected`, pero el orquestador todavía no lo
maneja: a los 30 segundos el `POST` responde `202` con `CREDITING`. Con la
petición **2** pasa lo mismo con `FundsRejected` y `RESERVING_FUNDS`.
:::

## Bloque B · El orquestador deshace en orden inverso

### PASO 3 · Los estados que deshacen

Cinco estados nuevos: dos caminos de vuelta y sus finales. `next()` también
recorre el camino de vuelta, y `onFailure()` dice por dónde empezar a deshacer
según el paso que falló.

{edit(O, 'domain/model/SagaStatus.java', highlight=[3])}

### PASO 4 · Fallar la saga

Igual que `advance`, pero hacia el primer estado que deshace.

{edit(O, 'domain/model/TransferSaga.java', highlight=[4])}

### PASO 5 · El caso de uso `fail`

Una operación nueva en el puerto de entrada y su implementación. Hace lo mismo
que avanzar: ignorar lo que no corresponde, guardar el estado nuevo y mandar
su comando. Los tres comandos que deshacen se agregan al `switch` de
`sendCommand`.

{edit(O, 'application/port/in/OrchestrateTransferUseCase.java', highlight=[5])}

{edit(O, 'application/service/OrchestrateTransferService.java', highlight=[5])}

### PASO 6 · El consumidor de respuestas

Cada rechazo termina el paso que lo esperaba; las respuestas de los pasos que
deshacen avanzan como cualquier otra. Si la respuesta es un rechazo, el
consumidor llama a `fail` en lugar de `advance`.

{edit(O, REPLIES, upto=6, highlight=[6], title_suffix=' · versión del PASO 6')}

:::info Verifica el bloque B
Reinicia el orquestador y ejecuta la petición **1**: en menos de un segundo
responde `200` con `COMPENSATED`. El log del orquestador cuenta el camino de
vuelta:

```text
[SAGA] Transfer 8d53...: RESERVING_FUNDS -> CREDITING
[SAGA] Transfer 8d53...: CREDITING failed -> RELEASING_FUNDS
[SAGA] Transfer 8d53...: RELEASING_FUNDS -> COMPENSATING_TRANSFER
[SAGA] Transfer 8d53...: COMPENSATING_TRANSFER -> COMPENSATED
```

La petición **1.1** muestra la transferencia `COMPENSATED` y la **1.2** que
`001-0001` no tiene nada reservado. La petición **2** responde `200` con
`FAILED`, y la **2.1** muestra el motivo en `transfers`.
:::

## Bloque C · `accounts` robusto: idempotencia y DLQ

### PASO 7 · Un comando se aplica una sola vez

Antes de ejecutar, se pregunta a Redis si ese `messageId` ya se procesó. Si
sí, se confirma el mensaje sin hacer nada y sin responder. Se marca
**después** de procesar: si el paso falla, el comando se puede volver a
intentar.

{edit(C, CONSUMER, upto=7, highlight=[7], title_suffix=' · versión del PASO 7')}

### PASO 8 · Reintentos con espera creciente

Un fallo pasajero (la base no responde, un bloqueo) se reintenta tres veces
con 1, 2 y 4 segundos de espera. Los reintentos quedan **dentro** de la
idempotencia: un intento que falla nunca marca el mensaje.

{edit(C, CONSUMER, highlight=[8])}

### PASO 9 · La DLQ de `accounts.commands`

Agotados los reintentos, el fallo llega a Kafka. Con `dead-letter-queue`, el
comando se copia a `accounts.commands.dlq` y el consumidor sigue con el
siguiente mensaje.

{props(C, '# -- SESION 5 - PASO 9')}

:::info Verifica el bloque C
Reinicia `accounts`. En Kafka UI (http://localhost:8091), produce **dos
veces** en `accounts.commands` el mismo mensaje, con clave `demo-idem-1`:

```json
{{"type": "ReserveFunds", "messageId": "11111111-1111-1111-1111-111111111111", "transferId": "demo-idem-1", "sourceAccount": "001-0002", "amount": 10}}
```

La petición **3** muestra `10.00` reservados una sola vez, y el log de
`accounts` muestra `[IDEMPOTENCY] Duplicate ReserveFunds skipped`. Para
devolver la reserva, produce con la misma clave un `ReleaseFunds` con otro
`messageId`:

```json
{{"type": "ReleaseFunds", "messageId": "33333333-3333-3333-3333-333333333333", "transferId": "demo-idem-1"}}
```

Ahora produce, con clave `demo-dlq-1`, un débito de una transferencia que no
tiene reserva:

```json
{{"type": "ConfirmDebit", "messageId": "22222222-2222-2222-2222-222222222222", "transferId": "demo-dlq-1"}}
```

El log muestra cuatro veces `[KAFKA] ConfirmDebit failed, retrying`, y unos
siete segundos después el mensaje aparece en `accounts.commands.dlq`, con el
motivo en la cabecera `dead-letter-reason`.
:::

## Bloque D · La auditoría de la saga

### PASO 10 · Anotar cada comando antes de mandarlo

El publicador guarda el paso en `PENDING` con el comando, el tópico de destino
y el JSON exacto, y **después** lo manda. `steps.save(step).replaceWith(sending)`
encadena las dos cosas en ese orden: la respuesta siempre encuentra su
registro.

{edit(O, 'infrastructure/adapters/out/kafka/KafkaSagaCommandPublisher.java', highlight=[10])}

### PASO 11 · Cerrar el paso con la respuesta

Antes de procesar la respuesta, el consumidor cierra el registro `PENDING` de
ese paso con el nombre de la respuesta, su JSON y cómo terminó: `FAILED` si es
un rechazo, `SUCCEEDED` si no. Una respuesta repetida ya no encuentra registro
pendiente y no cambia nada.

{edit(O, REPLIES, highlight=[11])}

:::info Verifica el bloque D
Reinicia el orquestador y ejecuta la petición **4** (camino feliz) y la
**4.1**: cinco registros `SUCCEEDED`, uno por paso, cada uno con el JSON del
comando, el de la respuesta y `durationMs`. Ejecuta otra vez la petición **1**
y después la **4.2**: `CreditTransfer` termina `FAILED` con `CreditRejected`, y
le siguen `ReleaseFunds` y `CompensateTransfer`.

```json
{{
  "step": "CREDITING",
  "command": "CreditTransfer",
  "destination": "transfers.commands",
  "commandPayload": {{"type": "CreditTransfer", "messageId": "9e3c...", "transferId": "8d53..."}},
  "status": "FAILED",
  "reply": "CreditRejected",
  "replyPayload": {{"type": "CreditRejected", "messageId": "1258...", "transferId": "8d53..."}},
  "sentAt": "2026-12-10T05:28:27.474Z",
  "repliedAt": "2026-12-10T05:28:27.552Z",
  "durationMs": 78
}}
```
:::

## Verificación final

| Qué | Dónde | Esperado |
|---|---|---|
| Crédito rechazado (`FAIL-`) | `POST /transfers` del orquestador | `200` con `COMPENSATED` |
| Reserva devuelta | `GET /accounts/001-0001` | Reservado `0.00`, disponible sin cambio |
| Sin saldo (`001-0003`, `500.00`) | `POST /transfers` del orquestador | `200` con `FAILED`; `001-0003` sigue en `50.00` |
| Comando repetido | Log de `accounts` | `[IDEMPOTENCY] Duplicate ReserveFunds skipped`, una sola reserva |
| Comando imposible | Kafka UI | El `ConfirmDebit` en `accounts.commands.dlq` tras cuatro intentos |
| Auditoría | `GET /sagas/{{id}}/steps` | Un registro por paso, con estado, destino y los dos JSON |
| Saga que no existe | `GET /sagas/does-not-exist/steps` | `404` |

## Lo que todavía falta

Detén `accounts`, ejecuta la petición **4** y vuelve a arrancarlo a los dos
minutos: la saga termina, pero nadie midió cuánto estuvo esperando, y en
`saga_step` el paso queda `PENDING` todo ese tiempo. Ahora detén el
orquestador en medio de una saga: al arrancar, nadie la retoma.

| Problema que se ve hoy | Lo resuelve |
|---|---|
| Un paso sin respuesta deja la saga esperando sin límite | Timeout por paso, con `saga_step.sentAt` como reloj |
| Al reiniciar el orquestador, las sagas a medio camino no avanzan | Recuperación al arrancar: reenviar el comando de cada saga no final |
| Un fallo en medio de la compensación no tiene salida | Revisión manual a partir de la auditoría |
| Seguir una saga entre cuatro logs es lento | Sesión 6: trazas con OpenTelemetry y Jaeger |

## Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| El `POST` con `FAIL-` responde `202` con `CREDITING` | `transfers` o el orquestador sin los pasos del bloque A o B | Revisa los PASOS 2 y 6, y que el servicio se reinició |
| El `POST` con `FAIL-` responde `202` con `RELEASING_FUNDS` | `accounts` no atiende `ReleaseFunds` | Revisa el PASO 1.3 y reinicia `accounts` |
| El segundo mensaje repetido también reserva | `accounts` sin el PASO 7, o el segundo mensaje tiene otro `messageId` | Produce exactamente el mismo JSON dos veces |
| El `ConfirmDebit` imposible no aparece en la DLQ | Falta el PASO 9, o no pasaron los siete segundos de reintentos | Revisa `failure-strategy=dead-letter-queue` y espera |
| `GET /sagas/{{id}}/steps` devuelve `[]` | La saga empezó antes del PASO 10 | Ejecuta una transferencia nueva |
| Un paso queda `PENDING` con su respuesta en Kafka | El orquestador sin el PASO 11 | Revisa el PASO 11 y reinicia el orquestador |
| El primer paso tras reiniciar tarda varios segundos | Kafka asigna las particiones al consumidor que acaba de arrancar | Nada que hacer: los pasos siguientes tardan milisegundos |
'''

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding='utf-8', newline='\n')
print('wrote', OUT.relative_to(ROOT))
