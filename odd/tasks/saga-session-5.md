# Saga lab · Session 5: orchestrated compensation, robustness and saga audit

Objective: build day 5 of the Saga lab on `session5-live` / `session5` of every service, and the Docusaurus Tema 13 generated from them.
Branches: backend `session5-live` / `session5` (local commits; push only when asked); docs repo `dev` (commit only when asked). Runner: `./gradlew test`, `scripts/replay.py`, `npm run build`.

## Specs

- S1 User: "ahora vamos a trabajar en la sesion 5, vamos a comenzar con la demostracion de compensacion con orquestacion, robustez: idempotencia con un ejemplo, dlq en accounts y finalizaremos con una demostracion de implementacion de almacenar la maquina de estado en base de datos, es decir conseguir que la saga guarde todos los pasos de una transaccion como un registro a manera de auditoria, cada registro tendra el estado con el que finalizo el payload con el que se ejecuto y el payload de respuesta, el destino que lo proceso, etc, informacion util. Recuerda que tengo dos horas por lo que la programacion debe ser sencilla, no uses bus de eventos. Crea la documentacion correspondiente en el tema 13"
- S2 Order of the class: compensation with orchestration, then idempotency (with an example), then DLQ in `accounts`, and last the saga audit.
- S3 Audit: one record per saga step. Each record holds the state it ended with, the payload it ran with, the reply payload, the destination that processed it, and other useful data.
- S4 Simple code for a 2-hour class; no Vert.x EventBus.
- S5 Docs in Tema 13 (hidden in production until the user asks to publish it).
- S6 Everything from sessions 2-4 still applies (skill `saga-live-coding`):
  - `session5-live` + guide = `session5`, and every PASO builds and starts;
  - edits are additive;
  - code in English, comments in Spanish, `.properties` ASCII;
  - never name the institution;
  - no branches, comments or setup in the docs;
  - deprecate, never delete.
- S7 Done means:
  - `REPLAY OK` (`--profile orchestration`);
  - `livecode check` reports 0 problems;
  - `./gradlew test` is green on both branches;
  - `npm run build` passes;
  - the session 5 e2e holds.

## Design (decided 2026-12-10)

- Contract (prebuilt, same copy in the three services):
  - new commands: `ReleaseFunds`, `FailTransfer(reason)`, `CompensateTransfer`;
  - new replies: `FundsRejected`, `CreditRejected`, `FundsReleased`, `TransferFailed`, `TransferCompensated`.
- New states:
  - funds rejected: `RESERVING_FUNDS` → `FAILING_TRANSFER` → `FAILED`;
  - credit rejected (reverse compensation): `CREDITING` → `RELEASING_FUNDS` → `COMPENSATING_TRANSFER` → `COMPENSATED`.
  - `SagaStatus.onFailure()` gives the first undo state; `next()` walks the undo chain.
- Participants (live): the command consumers reply to rejections (`FundsRejected`, `CreditRejected`) and run the undo commands with the existing use cases (release reservation, fail transfer, finish compensation).
- Idempotency (live, `accounts`): the command consumer skips a command whose `messageId` is already in Redis. It reuses `IdempotencyStore` from session 3. Example: the same `ReserveFunds` produced twice reserves once.
- DLQ (live, `accounts`): retries with backoff in the consumer, `failure-strategy=dead-letter-queue` to `accounts.commands.dlq` (topic added in saga-infra). Example: `ConfirmDebit` of a transfer without a reservation.
- Audit (`saga_step`, one row per step):
  - columns: step (saga state that sent it), command, destination topic, command payload, status (`PENDING`/`SUCCEEDED`/`FAILED`), reply, reply payload, sent and replied times;
  - prebuilt: domain `SagaStep`, port, entity, adapter, `GET /sagas/{id}/steps`;
  - live: the Kafka publisher saves the step before sending; the replies consumer closes the pending step of `(transferId, step)`. A repeated or unknown reply finds no pending step and changes nothing.
- Prebuilt also:
  - the session 4 PASO numbers become plain comments in the files edited live;
  - the switches get `default`, and the consumers keep their `Uni` in a variable, so every edit is additive.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S2-S4, S6 | inline | done | `session5-live`: orchestrator f9df434, 1608694, cadc893, 41ce7e5; accounts bde9464, 34309b1, 84a016a; transfers e22171e, 0130ec2, 250f263; red-pagos = `session4`; tests green |
| T2 | S1-S4, S6 | inline | done | `session5`: accounts 3b52f60 (PASO 1, 7-9), transfers 57f6982 (PASO 2), orchestrator b02dfb3 (PASO 3-6, 10-11), saga-infra 315244f (`sesion-05.http`); tests green; manual e2e passed, no ERROR |
| T3 | S5, S6 | inline | done | Tema 13 (hidden in production): 3 pages, 5 diagrams, `sesion-05.py`, `sesion-05-e2e.py`; check 12 blocks 0 problems; diagrams:check up to date; `--quick` REPLAY OK |
| T4 | S7 | inline | done | full replay `--profile orchestration` REPLAY OK (11 PASOs build and start, identical to `session5`, tests green, e2e passed incl. ReleaseFunds of the demo); build with Tema 13 visible SUCCESS; production build SUCCESS and excludes Tema 13 |

## Log

- L1 (2026-12-10) User: "ahora vamos a trabajar en la sesion 5, vamos a comenzar con la demostracion de compensacion con orquestacion, robustez: idempotencia con un ejemplo, dlq en accounts y finalizaremos con una demostracion de implementacion de almacenar la maquina de estado en base de datos, es decir conseguir que la saga guarde todos los pasos de una transaccion como un registro a manera de auditoria, cada registro tendra el estado con el que finalizo el payload con el que se ejecuto y el payload de respuesta, el destino que lo proceso, etc, informacion util. Recuerda que tengo dos horas por lo que la programacion debe ser sencilla, no uses bus de eventos. Crea la documentacion correspondiente en el tema 13"
- L2 (2026-12-10) The plan for day 5 lists Redis state, timeouts and recovery. The user chose their own content. Timeouts and recovery go to "Lo que todavía falta".
- L3 (2026-12-10) Found while testing: the reply was audited after the saga advanced, so `repliedAt` of a step came after `sentAt` of the next one. PASO 11.2 now closes the step before processing the reply.
- L4 (2026-12-10) `livecode.py` segments now follow brace depth (a PASO can add a whole `if` block or a method). Sessions 2-4 regenerate with no diff.
- L5 (2026-12-10) The Engram mirror `odd/saga-session-5/tasks` is pending: the auto-mode classifier refused `mem_save` because a hook changes its input.
- L6 (2026-12-10) The first full replay was stopped by the system for low memory at PASO 0; relaunched at the user's request ("relanza el replay"), it printed REPLAY OK.
