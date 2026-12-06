# Saga live coding — session services and guides

Objective: per-day live-coding microservices (one Gradle repo per service, branches `sessionN`) plus one Docusaurus topic per day with numbered guide comments. Branch: `dev` (docs); backend repos `main`/`sessionN-inicio`/`sessionN`. Delivery: ask-on-risk. Test runner: Gradle (`./gradlew test`), `npm run build`, `npm run diagrams:check`.

## Specs

- S1 "Ahora vamos a construir los servicios para los dias de clases ilustrativas, los días de codigo, empezaremos con el día 2 (martes)"
- S2 Services follow the reference services (cja-msa-pp-clients, cja-msa-sc-audit, cja-msa-sc-security): "el scaffold, la arquitectura de sus componentes, hexagonal, clean architecture, gradle, etc."
- S3 "Kafka, Redis, Base de datos, tienen que ejecutarse en local en docker, pero listo para conectarse a cualquier servicio externo."
- S4 "crear una rama en cada servicio para cada día" — decision: branch `session2` = Día 2 (start branch `session2-inicio`).
- S5 "no quiero comenzar de 0 ... debo tener cosas ya avanzadas y demostrar con live coding lo más importante" — Día 2 live: EventBus + Kafka; prebuilt: scaffold, dominio, Postgres, REST, red-pagos, docker, transferencia sin saga.
- S6 "cada día sea un nuevo tema en docusaurus explicando conceptos de lo que se va a ver, con diagramas y el código que vamos a agregar"
- S7 "comentarios guía a nivel de clase, interface, record, metodo, etc, numerados paso a paso en el orden de implementacion" and the same files with all the code in Docusaurus.
- S8 "construyas una base con todas las instrucciones para que lo tengas en cuenta siempre para cada sesión de este proyecto" — project skill.
- S9 Names: `cja-msa-cr-<servicio>` (cr = core); `red-pagos` without prefix. One repo per service.

## Tasks

- T1 S3 infra repo `saga-infra` — inline — done (saga-infra fac0e2f; compose up healthy)
- T2 S2,S9 `red-pagos` — inline — done (20e71b8; 3 tests green)
- T3 S2,S5 `cja-msa-cr-cuentas` — inline — done (main cb42a9c, session2 b10d591; 12 tests green both branches)
- T4 S2,S5 `cja-msa-cr-transferencias` — inline — done (main 7cad7f1, session2 412e326; 9 tests green both branches)
- T5 S4 branches main / session2-inicio / session2 — inline — done
- T6 S6,S7 Tema 10 pages + 4 diagrams — inline — done pending npm run build (docs uncommitted)
- T7 S8 skill `saga-live-coding` + AGENTS.md row — inline — done (uncommitted)

## Log

- L1 (2026-12-05) User request: build services for code days starting with día 2; reference services; docker infra; branch per session; prebuilt + live coding; numbered guide comments mirrored in Docusaurus; reusable skill.
- L2 (2026-12-05) Answers: one repo per service; session2 = Día 2; live = EventBus + Kafka; prefix `cja-msa-cr-`, `red-pagos` without prefix.
- L3 (2026-12-05) E2E on session2 jars with docker (Kafka on 19092 via .env because other project containers hold 9092/6379; local Postgres holds 5432 so lab default is 5440): happy path COMPLETADA, saldo 1000->900; sin-saga FALLA leaves 001-0002 at 300 FALLIDA; choreography FALLA- stuck FONDOS_RESERVADOS (motivates session 3).
- L4 (2026-12-05) Engram mem_save blocked by auto-mode classifier (hook rewrites input); mirror pending.
- L5 (2026-12-05) User: "red-pagos debe ser un repositorio, saga-infra debe ser un repositorio, sube todos los nuevos repositorios y sus ramas a mi github a la organizacion teamdroid-trainer". Created private repos teamdroid-trainer/{saga-infra,red-pagos,cja-msa-cr-cuentas,cja-msa-cr-transferencias}, pushed main, session2-inicio, session2; verified via gh api.
- L6 (2026-12-05) User: "Importante! Programa en ingles siempre, los comentarios en español, haz estos cambios en todo lo que implementaste. Haz que Kafka y Redis se ejecuten en los puerto por defecto, si hay otras instancias ocupando esos puertos en docker, detenlas y ejecuta las nuestras. En la documentacion de docusaurus no menciones esto "Repositorios y ramas", "Antes de empezar ... Si te pierdes"". Answers: rename repos to cja-msa-cr-accounts / cja-msa-cr-transfers; red-pagos repo name kept, code English (package paymentnetwork).
- L7 (2026-12-05) Done: code translated with a token-level script (comments untouched except code references); commits "refactor: write code in English, keep comments in Spanish" on main/session2-inicio and a merge commit on session2 (no history rewrite); tests green on both branches; GitHub repos renamed and pushed; stopped opauth-kafka and opauth-valkey; E2E on 9092/6379 OK (COMPLETED, without-saga FAILED with debit kept, FAIL-1 stuck FUNDS_RESERVED). Local folders cja-msa-cr-cuentas/-transferencias locked by VS Code Java server: fresh clones created as cja-msa-cr-accounts/-transfers; old folders to delete by the user. Docs: names updated, sections removed, 4 diagrams rebuilt, livecode check 0 drift.
- L8 (2026-12-06, user): "En la documentación de docusaurus nunca hagas mencion a los comentarios del código ni las ramas como esto [intro de la página 3], explica lo que se va a hacer en la sesión de codificación. En los repositorios revisa el encode por que al abrirlo en IntellijIDEA me encontré con esto en el application properties "# ââ OpenAPI / Swagger UI ââââ…", seguramente todos están así".
  Done: files were valid UTF-8; IntelliJ reads .properties as ISO-8859-1. Added `.editorconfig` (charset utf-8) to the 4 repos and made the .properties rules ASCII, on main/session2-inicio plus a merge on session2, pushed. Page 3 intro rewritten (flow of the session), comment/branch mentions removed, skill rule added; livecode check 0 drift.
- L9 (2026-12-06, user): "en lo smicroservicios aún hay caracteres por arreglar [captura de application.properties con conexiÃ³n y SESIÃ“N 2 Â·] en todos esos archivos".
  Done: IntelliJ ignores the editorconfig charset for .properties. Every .properties is now pure ASCII (comments without accents, values with `\uXXXX` escapes; java.util.Properties decodes them, checked). Commits red-pagos 81972ce, accounts c97c971/5c5fdd0, transfers e23e9ad/341dc8f, pushed. Generator markers now `# -- SESION 2 - PASO`; livecode check 0 drift.
- L10 (2026-12-06, user): "el servicio de transferencias ante un tiemout debe responder un http relacionado a timeout en lugar de 500 yn un mensaje en el body acorde [...]. El servicio red-pagos se comporta como BANRED, debe recibir cuentas de otras instituciones no cuentas del mismo banco que hace la transaccion, entonces puedes usar otros formatos y usar uno en especifico para hacer referencia a que la cuenta no existe".
  Done: transfers answers 504 PAYMENT_NETWORK_TIMEOUT (PaymentNetworkTimeoutException, 3 new tests RED->GREEN, 12/12), 422 reason read from the red-pagos body, plus the Uni<Void> debit fix (6d9570e, merge 16813c8). red-pagos: target `<institution 3 digits>-<account 10 digits>`, `001-...` 422 SAME_INSTITUTION, `...-0000000000` 422 ACCOUNT_NOT_FOUND, `...-9999999999` slow, other format 400; test port 0 (45541cf, 5/5). saga-infra http file updated (32cb084). All pushed. Docs pages 1-3, 2 diagrams and skill test data updated; "socio" replaced by "cliente". Live E2E checked.
- L11 (2026-12-06, user): "MANTEN EL SLOW Y EL FAIL COMO PREFIJO DE LAS CUENTAS PARA DEMOSTRAR ESOS CASOS, ESO NO TE PEDI CAMBIAR, SOLO EL FORMATO DE LAS CUENTAS DESTINO, NO QUIERO QUE SEAN LAS MISMAS CUENTAS QUE MENAJEMOS EN EL SERVICIOS ACCOUNTS".
  Done: red-pagos restores `payment-network.fail-prefix`/`slow-prefix` (PAYMENT_NETWORK_FAIL_PREFIX / SLOW_PREFIX) on top of the interbank format: `FAIL-002-1234567890` 422 ACCOUNT_NOT_FOUND, `SLOW-002-1234567890` late, `001-...` 422 SAME_INSTITUTION, 0000000000/9999999999 no longer special; new SLOW test, 6/6 (54b697f). transfers references 12/12 (3021ed9, merge be73c24). saga-infra http (afa90ff). All pushed. Docs pages 1 and 3, 2 diagrams, skill updated; livecode 0 drift; diagrams:check 24 OK. Live: FAIL- 422, SLOW- 504 in 3.5 s.
- L12 (2026-12-06, user): "cada rama de sesion por ejemplo session2, session3 tendrá el código completo de lo que se enseñará en su sesión y también tendrá una rama session2-live, session3-live, etc que será una rama paralela SIN EL CODIGO que yo deberé ir agregando el live codign [...] Se muy precavido con esto, no deben existir errores, si la rama live no tiene la base de la rama session y lo que está escrito en docusaurus provoca que el proyecto que no funciona entonces habrás hecho un mal trabajo. Comencemos con la sesión 2."
  Answers: rename session2-inicio to session2-live; remove the placeholder comments; verify that every PASO builds and starts.
  Done so far: placeholders removed on main/session2-live (accounts 33301b1, transfers 60c281e) and merged into session2 with -X ours (01dca86, 301a435; only README changed on session2). Local rename in the 4 repos. Guide blocks now say where they go (new/edit/props helpers). New scripts/replay.py + verify-infra.compose.yml + sessions/sesion-02-e2e.py; skill documents the scheme.
- L13 (2026-12-06) User: "1: si, 2: si, 3: si". The note on WARN SRMSG00207/00208 was added to page 3 (PASOS 1-2, 5-10, 12-15). replay.py now caps memory (Gradle --no-daemon with -Xmx768m, services with -Xmx256m). REPLAY OK: PASO 0-24, identical to session2, tests green, e2e passed. Pushed main/session2/session2-live in all 4 repos; remote session2-inicio deleted.
