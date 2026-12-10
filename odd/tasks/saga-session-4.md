# Saga lab · Session 4: own orchestrator, state machine, happy path

Objective: build day 4 of the Saga lab (orchestrated saga, happy path) on `session4-live` / `session4` of every service, and the Docusaurus Tema 12 generated from them.
Branches: backend `session4-live` / `session4` (commits local, push only when asked); new repo `cja-msa-cr-orchestrator`; docs repo `dev`. Delivery: commit and push only when the user asks. Runner: `./gradlew test`, `scripts/replay.py`, `npm run build`.

## Specs

- S1 User: "ahora vamos a trabajar en la sesion 4, saga con orquestacion, trata de que sea sencillo recuerda que tengo 2 horas para explicar este tema en livecoding, aqui no utilices el bus de eventos."
  - Plan, día 4. Objective: "Pasar el control del flujo a un orquestador propio con una máquina de estados explícita". Verification: "El orquestador dirige cada paso hasta completar la transferencia. El avance de la saga se puede seguir estado por estado."
  - No Vert.x EventBus in the session 4 code: Kafka and REST adapters call the use cases directly.
- S2 Entry: the user chose "El orquestador es la entrada". `POST /transfers` on the orchestrator (8083) starts the saga and sends a command to `transfers` to register the transfer.
- S3 Mode: the user chose "Perfil orchestration (Recomendado)". `accounts` and `transfers` started with the Quarkus profile `orchestration` turn off the choreography channels and turn on the command channels. Without the profile they keep the session 3 choreography.
- S4 Saga state: the user answered "en una base de datos postgresql". The orchestrator stores each saga in `db_cr_orchestrator`.
- S5 Everything from sessions 2 and 3 still applies (skill `saga-live-coding`):
  - `session4-live` + guide = `session4`, and every PASO builds and starts;
  - code in English, comments in Spanish, `.properties` ASCII;
  - never name the institution;
  - no branches, comments or setup in the docs;
  - an implementation that is replaced is deprecated, never deleted.
- S6 Done means:
  - `REPLAY OK`;
  - `livecode check` reports 0 problems;
  - `./gradlew test` is green on both branches;
  - `npm run build` passes;
  - `saga-infra/http/sesion-04.http` and the e2e hold.

## Design (decided 2026-12-09, happy path only)

- One id: the orchestrator creates the `transferId`. It travels in every command and reply as the correlation id, and it is the Kafka key.
- Commands:
  - `transfers.commands`: `InitiateTransfer`, `CreditTransfer`, `CompleteTransfer`;
  - `accounts.commands`: `ReserveFunds`, `ConfirmDebit`.
- Replies on `saga.replies`: `TransferInitiated`, `FundsReserved`, `TransferCredited`, `DebitConfirmed`, `TransferCompleted`.
- The contract is `SagaCommand` / `SagaReply`, the same copy in the three services.
- State machine `SagaStatus` (each state waits for one reply): INITIATING_TRANSFER → RESERVING_FUNDS → CREDITING → CONFIRMING_DEBIT → COMPLETING → COMPLETED.
  - A reply for another state is ignored, so a repeated reply does nothing.
  - The service sends the command of the state it enters.
- Prebuilt (`session4-live`):
  - orchestrator: scaffold, contract, `TransferSaga` skeleton, `SagaStatus` constants, persistence;
  - participants: contract, and `transfers` accepts a given id.
- Live (`session4`):
  - orchestrator: `SagaStatus.next`, `TransferSaga.advance`, command publisher, start use case + service, REST, advance, replies consumer;
  - participants: command consumers (`@Incoming` + `@Outgoing` returning the reply) and the `%orchestration` properties.
- Compensation, timeouts and failure replies are left for session 5.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S2, S3, S5 | inline | done | `session4-live`: transfers e3d0a21 + 13befd0, accounts fd2a306 + 5d54d8e (contract, given id, `saga.events.enabled`); tests green |
| T2 | S2, S4, S5 | inline | done | new repo `cja-msa-cr-orchestrator`: `main` = `session4-live` 577911e; tests 3 classes green |
| T3 | S1-S5 | inline | done | `session4`: orchestrator a2a5e63 + 412462d, transfers abb970b, accounts 6838c88; manual run 200 COMPLETED, no ERROR |
| T4 | S6 | inline | done | saga-infra 6a13e72 (`session4-live` = `session4`); red-pagos `session4` = `session3`; `replay.py --profile` |
| T5 | S1, S5 | inline | done | Tema 12 (hidden in production): 3 pages, 4 diagrams, `sesion-04.py`, `sesion-04-e2e.py`; check 14 blocks 0 problems; `--quick` REPLAY OK; dev build SUCCESS |
| T6 | S6 | inline | done | full replay `--profile orchestration` REPLAY OK (14 PASOs build and start, identical to `session4`, tests green, e2e passed); session 3 e2e passes on `session4` without profile; production build excludes Tema 12 |

## Log

- L1 (2026-12-09) User: "ahora vamos a trabajar en la sesion 4, saga con orquestacion, trata de que sea sencillo recuerda que tengo 2 horas para explicar este tema en livecoding, aqui no utilices el bus de eventos."
- L2 (2026-12-09) Answers:
  - entry: "El orquestador es la entrada";
  - mode: "Perfil orchestration (Recomendado)";
  - state: "en una base de datos postgresql".
- L3 (2026-12-09) Found while testing: in orchestration mode the participants kept publishing choreography events. Back in choreography they were replayed (double debit). Fix: `saga.events.enabled`, prebuilt in the outbox publishers, `%orchestration...=false` live in PASO 9.1 and 13.1.
- L4 (2026-12-09) Found while testing: a reply for a saga missing from the database (the orchestrator recreates it on restart) threw and would stop the consumer. Now it is ignored with a log (PASO 7.4).
- L5 (2026-12-09) The session 3 e2e passes on the `session4` participants without the profile (choreography unchanged). The full session 4 replay prints REPLAY OK.
