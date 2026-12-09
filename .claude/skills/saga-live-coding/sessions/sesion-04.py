"""Generates the live-coding guide of session 4 from the `session4` branches.

    python .claude/skills/saga-live-coding/sessions/sesion-04.py <backend-root>

Writes docs/backend-java-quarkus/12-saga-sesion-04/03-live-coding-orquestador.mdx.
Edit the narrative here, never the generated page.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import livecode as L  # noqa: E402

BACKEND = sys.argv[1]
BRANCH = 'session4'
ROOT = HERE.parents[3]
OUT = ROOT / 'docs/backend-java-quarkus/12-saga-sesion-04/03-live-coding-orquestador.mdx'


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

page = f'''---
id: s04-live-coding-orquestador
title: "3. Live coding: orquestador propio"
sidebar_label: "3. Live coding: orquestador"
description: "Guía paso a paso de la sesión 4: 14 pasos para que un orquestador propio dirija la transferencia con una máquina de estados, comandos y respuestas por Kafka."
---

{{/* Página generada por .claude/skills/saga-live-coding/sessions/sesion-04.py. No la edites a mano. */}}

# Live coding: orquestador propio

En esta sesión la saga deja de ser una cadena de reacciones y pasa a tener un
**director**. Al terminar, el cliente pide la transferencia al orquestador y
este la lleva paso a paso hasta `COMPLETED`:

1. El orquestador recibe `POST /transfers`, crea la saga en
   `INITIATING_TRANSFER` con un `transferId` nuevo y manda `InitiateTransfer`.
2. `transfers` registra la transferencia con ese mismo id y responde
   `TransferInitiated` en `saga.replies`.
3. Cada respuesta hace avanzar la máquina de estados un paso, y el estado nuevo
   manda su comando: `ReserveFunds`, `CreditTransfer`, `ConfirmDebit` y
   `CompleteTransfer`.
4. `accounts` y `transfers` hacen lo que se les pide y responden; no saben qué
   viene después.
5. Con `TransferCompleted` la saga llega a `COMPLETED` y el `POST` responde
   `200`.

El repositorio del orquestador ya trae la tabla de sagas, los estados y la
consulta `GET /sagas/{{transferId}}`; el contrato de comandos y respuestas
viene listo en los tres servicios. Ningún adaptador usa el bus interno: los
consumidores de Kafka y el recurso REST llaman al caso de uso directamente.
Los 14 pasos se agrupan en cuatro bloques, y cada bloque termina con algo que
se puede verificar.

<ArchifyDiagram id="saga-sesion-04/03-orquestacion-pasos.sequence" minHeight={{820}} />

| Bloque | Pasos | Servicio | Resultado visible |
|---|---|---|---|
| A | 1-8 | `orchestrator` | La saga en `INITIATING_TRANSFER` y `InitiateTransfer` en Kafka |
| B | 9-10 | `transfers` | La transferencia `INITIATED` con el id del orquestador y `TransferInitiated` |
| C | 11-12 | `orchestrator` | La saga avanza a `RESERVING_FUNDS` y manda `ReserveFunds` |
| D | 13-14 | `accounts` | La saga completa: `200` con `COMPLETED` |

`POST /transfers` del orquestador espera a que la saga termine y responde `200`
con el estado final. Si en 30 segundos no termina, responde `202` con el
estado de ese momento. Hasta el bloque D ninguna saga termina: el `POST`
tarda esos 30 segundos y la respuesta muestra dónde se detuvo.

## Bloque A · El orquestador y su máquina de estados

### PASO 1 · El estado que sigue

`SagaStatus` ya tiene los seis estados. Falta la regla que los encadena:
terminado un paso, cuál sigue. Toda la secuencia de la saga está en este
`switch`.

{edit(O, 'domain/model/SagaStatus.java', highlight=[1])}

### PASO 2 · Avanzar la saga

`isWaitingFor` responde si una respuesta corresponde al estado actual. Una
respuesta repetida o fuera de orden no corresponde y se ignora: la máquina de
estados también protege contra duplicados. `advance` pasa al estado
siguiente.

{edit(O, 'domain/model/TransferSaga.java', highlight=[2])}

### PASO 3 · Puerto de salida: los comandos

Un método por comando. La aplicación pide un paso; no sabe de Kafka.

{new(O, 'application/port/out/SagaCommandPublisher.java')}

### PASO 4 · Canales de los comandos

Un canal por servicio: cada comando va al tópico de quien lo tiene que hacer.

{props(O, '# -- SESION 4 - PASO 4', '# -- SESION 4 - PASO 11')}

### PASO 5 · Adaptador de Kafka

Traduce cada paso al record del contrato y lo publica con el `transferId`
como clave: todos los mensajes de una saga caen en la misma partición.

{new(O, 'infrastructure/adapters/out/kafka/KafkaSagaCommandPublisher.java')}

### PASO 6 · Puerto de entrada

Dos operaciones: arrancar la saga y registrar que un paso terminó.

{new(O, 'application/port/in/OrchestrateTransferUseCase.java')}

### PASO 7 · El orquestador

Arrancar y avanzar hacen lo mismo al final: guardar el estado y mandar el
comando que ese estado pide. El orden importa: `save` confirma su propia
transacción antes de que salga el comando, así la respuesta siempre encuentra
la saga en el estado que la espera.

{new(O, 'application/service/OrchestrateTransferService.java')}

### PASO 8 · `POST /transfers`

La entrada del cliente. Llama al caso de uso directamente y espera el final de
la saga consultándola cada 300 ms.

{new(O, 'infrastructure/adapters/in/rest/TransferSagaResource.java')}

:::info Verifica el bloque A
Ejecuta la petición **1**. A los 30 segundos responde `202` con
`INITIATING_TRANSFER`: nadie atiende el comando todavía. El log del
orquestador muestra `[SAGA] Transfer ... started` y
`[KAFKA] -> transfers.commands InitiateTransfer`, y en Kafka UI el tópico
`transfers.commands` tiene el mensaje con el `transferId` como clave.
`GET /sagas/{{id}}` devuelve el mismo estado.
:::

## Bloque B · `transfers` atiende comandos

### PASO 9 · El perfil `orchestration`

Con el perfil `orchestration`, `transfers` deja la coreografía: no publica
eventos ni lee `accounts.events`. En su lugar lee `transfers.commands` y
escribe en `saga.replies`. Sin el perfil, sigue igual que en la sesión 3.

{props(T, '# -- SESION 4 - PASO 9')}

### PASO 10 · Consumidor de comandos

El método lee un comando y **devuelve** la respuesta: con `@Incoming` y
`@Outgoing`, Quarkus escribe lo que devuelve en `saga.replies`. Si devuelve
`null`, no publica nada. `InitiateTransfer` reutiliza el caso de uso de
siempre, ahora con el id que manda el orquestador.

{new(T, 'infrastructure/adapters/in/kafka/SagaCommandsConsumer.java')}

:::info Verifica el bloque B
Reinicia `transfers` con el perfil `orchestration`
(`QUARKUS_PROFILE=orchestration`) y ejecuta la petición **1**. El log de
`transfers` muestra `[KAFKA] <- transfers.commands InitiateTransfer` y
`[KAFKA] -> saga.replies TransferInitiated`. La petición **1.2** devuelve la
transferencia `INITIATED` con el mismo id que la saga. El orquestador todavía
no lee las respuestas: el `POST` responde `202` con `INITIATING_TRANSFER`.
:::

## Bloque C · El orquestador escucha las respuestas

### PASO 11 · Canal de las respuestas

Todas las respuestas llegan a un solo tópico. El `transferId` dice a qué saga
pertenece cada una: es el id de correlación.

{props(O, '# -- SESION 4 - PASO 11')}

### PASO 12 · Consumidor de respuestas

Cada respuesta se traduce al paso que terminó, el estado que la esperaba, y
el caso de uso hace el resto.

{new(O, 'infrastructure/adapters/in/kafka/SagaRepliesConsumer.java')}

:::info Verifica el bloque C
Ejecuta la petición **1**. El log del orquestador muestra
`[SAGA] Transfer ...: INITIATING_TRANSFER -> RESERVING_FUNDS` y
`[KAFKA] -> accounts.commands ReserveFunds`. A los 30 segundos el `POST`
responde `202` con `RESERVING_FUNDS`: la saga espera a `accounts`.
:::

## Bloque D · `accounts` atiende comandos

### PASO 13 · El perfil `orchestration` en `accounts`

El mismo cambio del PASO 9: con el perfil, `accounts` lee `accounts.commands`
y responde en `saga.replies`.

{props(C, '# -- SESION 4 - PASO 13')}

### PASO 14 · Consumidor de comandos

`ReserveFunds` y `ConfirmDebit` llaman a los casos de uso T1 y T3 de siempre.
Si no hay saldo, `reserve` no devuelve reserva y el consumidor no responde:
el rechazo llega con la compensación, en la sesión 5.

{new(C, 'infrastructure/adapters/in/kafka/SagaCommandsConsumer.java')}

:::info Verifica el bloque D
Reinicia `accounts` con el perfil `orchestration`. Al arrancar lee el
`ReserveFunds` que quedó en Kafka en el bloque C, y esa saga también termina.
Ejecuta la petición **1**: en menos de un segundo responde `200` con
`COMPLETED`. El log del orquestador cuenta la saga estado por estado:

```text
[SAGA] Transfer 7c1e... started: INITIATING_TRANSFER
[SAGA] Transfer 7c1e...: INITIATING_TRANSFER -> RESERVING_FUNDS
[SAGA] Transfer 7c1e...: RESERVING_FUNDS -> CREDITING
[SAGA] Transfer 7c1e...: CREDITING -> CONFIRMING_DEBIT
[SAGA] Transfer 7c1e...: CONFIRMING_DEBIT -> COMPLETING
[SAGA] Transfer 7c1e...: COMPLETING -> COMPLETED
```

La petición **2** muestra que `001-0001` bajó `100.00` por cada saga
completada y no tiene nada reservado.
:::

## Verificación final

| Qué | Dónde | Esperado |
|---|---|---|
| Camino feliz | `POST /transfers` del orquestador | `200` con `COMPLETED` |
| Estado de la saga | `GET /sagas/{{id}}` | `COMPLETED` |
| Mismo id en `transfers` | `GET /transfers/{{id}}` en `transfers` | `COMPLETED` con `networkReference` |
| Saldo origen | `GET /accounts/001-0001` | `100.00` menos por cada saga completada, reservado `0.00` |
| Avance de la saga | Log del orquestador | Seis líneas `[SAGA]`, una por estado |
| Coreografía apagada | Kafka UI | Sin mensajes nuevos en `transfers.events` ni `accounts.events` |

## Lo que todavía falta

Ejecuta la petición **3** (`001-0003` no tiene saldo). `accounts` no reserva y
no responde: a los 30 segundos el `POST` responde `202` con `RESERVING_FUNDS`,
y la saga se queda ahí. Lo mismo pasa con `FAIL-002-1234567890`: la red
rechaza y la saga se queda en `CREDITING` con los fondos reservados.

Ahora detén el orquestador en medio de una saga y vuelve a arrancarlo: la saga
está en la base, pero nadie la retoma.

| Problema que se ve hoy | Lo resuelve |
|---|---|
| Un rechazo deja la saga esperando una respuesta que no llega | Sesión 5: respuestas de fallo y compensación en orden inverso |
| Si un servicio no responde, nadie mide cuánto lleva la saga esperando | Sesión 5: timeout por paso |
| Al reiniciar el orquestador, las sagas pendientes no avanzan | Sesión 5: recuperación al arrancar |

## Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| El `POST` responde `202` con `INITIATING_TRANSFER` | `transfers` arrancó sin el perfil `orchestration` | Arráncalo con `QUARKUS_PROFILE=orchestration` (PASO 9) |
| La saga se queda en `RESERVING_FUNDS` con saldo suficiente | `accounts` arrancó sin el perfil `orchestration` | Arráncalo con `QUARKUS_PROFILE=orchestration` (PASO 13) |
| `SRMSG00207: Some components are not connected` en el arranque | Es un aviso esperado: el canal apagado por el perfil deja su método sin entrada | Nada que hacer |
| `[SAGA] Transfer ...: reply for ... ignored` | La respuesta es de una saga que ya no está en la base (el orquestador la recrea al reiniciar) o de un paso que ya avanzó | Nada que hacer: las sagas nuevas avanzan |
| Una transferencia sin orquestador se reserva dos veces al volver a coreografía | Se usó una versión sin el PASO 9.1: los eventos se acumularon en Kafka | Verifica `%orchestration.saga.events.enabled=false` en los dos servicios |
'''

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding='utf-8', newline='\n')
print('wrote', OUT.relative_to(ROOT))
