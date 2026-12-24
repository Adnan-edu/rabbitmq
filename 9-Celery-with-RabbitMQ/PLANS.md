# PLANS.md — End-to-End Celery + RabbitMQ Integration (As-Built & Evidence Ledger)

**Implementation status:** Phases 0–10 implemented (`2026-11-26`); **evidence-led audit completed `2026-12-24`** with verified blockers recorded in §13; **`B1`, `B3`–`B7` fixed and re-verified `2026-12-24T01:21Z`–`01:35Z`; `B2` and `B8` fixed and re-verified `2026-12-24T01:40Z`–`01:46Z`**.
**Scope:** `9-Celery-with-RabbitMQ/` (no added features, phases, services, or scope beyond Chapter 5).
**Topic source (primary):** Walter Oliveira, *Python with RabbitMQ: Scalable messaging with Python* (2025), Chapter 5, **PDF pp. 400–519**. *(Workspace cleanup `2026-12-24`: the source-book copies, derived Markdown index, legacy snippet directory, generated log artifacts, and Python/pytest caches were removed; source, scripts, tests, deploy files, README, and this ledger remain.)*
**Audit environment (`2026-12-24T00:51Z`–`01:06Z`):**
- Git HEAD: `c7178d2f8409d86158cd68709d30cdb7ae2417fe` (working tree has untracked `9-Celery-with-RabbitMQ/`, `.github/`, `ENHANCE_PLAN.md`, and modified root `.gitignore`/`README.md`)
- Runtime: Python `3.13.14` (`../.venv`), macOS `arm64`, Docker Engine `29.6.1`
- Pinned Python packages verified via `importlib.metadata`: `celery==5.7.0`, `kombu==5.7.0`, `amqp==5.4.2`, `pika==1.4.4`, `redis==8.2.0`, `flower==2.2.0`, `cryptography==50.0.2`, `pytest==9.2.0`, `pytest-timeout==2.4.0`
- Isolated disposable server versions verified during this audit (not inferred from floating tags): **RabbitMQ `4.4.0`** (`rabbitmq:4-management`, `sha256:af6f50d38098...`) and **Redis `7.4.11`** (`redis:7-alpine`, `sha256:ff02b58f971e...`, `save ""`, `appendonly no`). Shared host containers (`rabbitmq`, `celery-redis`) and volumes were left untouched.

---

## Executive Verification Summary

Fresh checks run on `2026-12-24` are separated strictly from dated historical logs (`2026-11-26`). Skipped and deselected tests are never counted as passes.

### Follow-up fixes verified (`2026-12-24T01:21Z`–`01:22Z`)

Minimal fixes for `B1` and `B7` only; all other blockers/defects in §13 untouched. RabbitMQ (`5672`) and Redis (`6379`, `26379`) were stopped for both unit gates.

| Gate / Check | Exact Command / Environment | Exit | Counts (Pass / Fail / Skip / Deselected) | Status |
|---|---|---|---|---|
| **Offline unit gate** | `python -m pytest -q -m unit` (RabbitMQ `5672` & Redis `6379` closed) | `0` | `68 passed, 0 failed, 0 skipped, 21 deselected` | **Verified now — `B1`, `B7` resolved** (65 existing + 3 newly `@pytest.mark.unit` in `test_results.py`) |
| **Offline unit gate with overridden backend** | `CELERY_RESULT_BACKEND=redis://localhost:26379/0 python -m pytest -q -m unit` (RabbitMQ & Redis closed) | `0` | `68 passed, 0 failed, 0 skipped, 21 deselected` | **Verified now — `B7` resolved** (`test_result_backend_is_redis` isolated from `CELERY_RESULT_BACKEND`) |
| **Full offline collection & skip check** | `python -m pytest -q -rsx -o addopts=""` (RabbitMQ & Redis closed) | `0` | `68 passed, 0 failed, 21 skipped, 0 deselected` | **Verified now — `B1`, `B7` resolved** (89 total: 68 `unit`, 2 `integration`, 17 `e2e`, 2 `e2e+slow`; Redis integration skips via `not redis_ok`) |
| **Unit collection breakdown** | `python -m pytest -m unit --collect-only -q` | `0` | `68/89 collected, 21 deselected` | **Verified now** |

Raw summary lines from the fresh runs (`2026-12-24T01:21Z`–`01:22Z`):
- `python -m pytest -q -m unit` → `68 passed, 21 deselected in 0.17s` (exit `0`)
- `CELERY_RESULT_BACKEND=redis://localhost:26379/0 python -m pytest -q -m unit` → `68 passed, 21 deselected in 0.17s` (exit `0`)
- `python -m pytest -q -rsx -o addopts=""` → `68 passed, 21 skipped in 0.15s` (exit `0`)

### Follow-up fixes verified (`2026-12-24T01:33Z`–`01:35Z`)

Minimal fixes for `B3`, `B4`, `B5`, and `B6` only; other open items in §13 (`B2`, `B8`–`B10`) untouched. The offline unit gate ran with RabbitMQ (`5672`) and Redis (`6379`/`26379`) stopped. The e2e+slow gate ran against disposable isolation containers (`rabbitmq:4-management` = RabbitMQ `4.4.0`, `sha256:af6f50d38098...`, host port `25672`; `redis:7-alpine` = Redis `7.4.11`, `sha256:ff02b58f971e...`, host port `26379`, `--save "" --appendonly no`) plus all 4 worker lanes (`./scripts/start_workers.sh`) with `RABBITMQ_PORT=25672 CELERY_RESULT_BACKEND=redis://localhost:26379/0` exported.

| Gate / Check | Exact Command / Environment | Exit | Counts (Pass / Fail / Skip / Deselected) | Status |
|---|---|---|---|---|
| **Offline unit gate** | `python -m pytest -q -m unit` (RabbitMQ `5672` & Redis `6379` closed) | `0` | `68 passed, 0 failed, 0 skipped, 21 deselected` (`0.23s`) | **Verified now — `B3`, `B4`, `B5`, `B6` fixed** |
| **Full e2e + slow suite** | `python -m pytest -m "e2e or slow" -q -rsx` (isolated RabbitMQ `4.4.0` on `25672`, Redis `7.4.11` on `26379`, 4 lanes) | `0` | `19 passed, 0 failed, 0 skipped, 70 deselected` (`20.53s`) | **Verified now — `B5` real v2 replay path passes** |
| **Targeted B5 replay test** | `python -m pytest tests/test_e2e.py::test_dead_letter_replay -q -rsx` (isolated stack) | `0` | `1 passed, 0 failed, 0 skipped` (`0.51s`) | **Verified now** — real worker-rejected Celery v2 dead letter replayed to first-death queue `default`; properties preserved, `retries` bumped, re-dead-letter inspected |
| **Live queue report (B4)** | `python scripts/check_queues.py` (isolated stack) | `0` | Header `queue messages consumers`; rows: `default 0 1`, `high_priority 0 1`, `low_priority 0 1`, `io 0 1`, `cpu 0 1`, `dead_letter 0 0` | **Verified now** — no misleading `unacked` column |
| **Config semantics check (B3/B6)** | Direct `celery_app.app` introspection (RabbitMQ & Redis closed) | `0` | `worker_task_log_format` equals `logging.TASK_LOG_FORMAT` and is read by `celery.app.log.Logging(app).task_format`; `task_acks_on_failure=False`, `task_acks_on_timeout=True`, `broker_transport_options={'confirm_publish': True}` | **Verified now** |

Raw summary lines from the fresh runs (`2026-12-24T01:33Z`–`01:35Z`):
- `2026-12-24T01:33:54Z` `python -m pytest -q -m unit` → `68 passed, 21 deselected in 0.23s` (exit `0`)
- `2026-12-24T01:34:58Z`–`01:35:19Z` `python -m pytest -m "e2e or slow" -q -rsx` → `19 passed, 70 deselected in 20.53s` (exit `0`)
- `2026-12-24T01:35:23Z`–`01:35:24Z` `python -m pytest tests/test_e2e.py::test_dead_letter_replay -q -rsx` → `1 passed in 0.51s` (exit `0`)

### Follow-up fixes verified (`2026-12-24T01:40Z`–`01:46Z`)

Minimal fixes for `B2` and `B8` only; `B9` deferred items (`task_annotations`, Compose profiles) and `B10` unverified boundaries remain untouched. Clean-room CI path was exercised locally against disposable `rabbitmq:4-management` (`4.4.0`) and `redis:7-alpine` (`7.4.11`) containers **not** named `rabbitmq`/`celery-redis` on isolated ports `25672`/`26379`, with `CI=true` so `run_e2e.sh` skipped `docker compose up -d`. All disposable containers were removed after the runs.

| Gate / Check | Exact Command / Environment | Exit | Counts (Pass / Fail / Skip / Deselected) | Status |
|---|---|---|---|---|
| **Shell syntax & Compose validation** | `for f in scripts/*.sh; do bash -n "$f" \|\| exit 1; done` & `docker compose config` | `0` | 9/9 scripts OK; Compose config valid | **Verified now** |
| **Offline unit gate** | `python -m pytest -q -m unit` (default broker/Redis ports `5672`/`6379` closed) | `0` | `68 passed, 0 failed, 0 skipped, 21 deselected` (`0.17s`) | **Verified now** |
| **Clean-room CI full harness** | `CI=true RABBITMQ_HOST=localhost RABBITMQ_PORT=25672 CELERY_RESULT_BACKEND=redis://localhost:26379/0 ./scripts/run_e2e.sh --tier full` (disposable containers on isolated ports, `SKIP_COMPOSE` path) | `0` | `19 passed, 0 failed, 0 skipped, 70 deselected` (`21.31s`) | **Verified now — `B2` fixed** (protocol readiness probes + no Compose startup; all 6 queues reported with `dead_letter 0`) |
| **`CELERY_BROKER_URL` script/helper path** | `CELERY_BROKER_URL=pyamqp://guest:guest@localhost:25672// CELERY_RESULT_BACKEND=redis://localhost:26379/0 ./scripts/verify_setup.sh`, `python scripts/check_queues.py`, `python scripts/replay_dead_letter.py --dry-run --json` | `0` | `verify_setup: OK` (broker URL `pyamqp://guest:***@localhost:25672//`); queue table `default 0 1`, `dead_letter 6 0`; replay dry-run JSON `{"replayed": 1, ...}` | **Verified now — `B8` fixed** |
| **`pika_connection` env resolution** | Direct Python checks of `connection_parameters()` / `broker_address()` with default env, explicit `CELERY_BROKER_URL` (`amqp://alice:s%40cret@example.test:5678/my%2Fvhost`), and `amqps://...` | `0` | Correct host/port/vhost/credentials; `amqps` resolves port `5671` with `ssl_options` set | **Verified now — `B8` fixed** |

Raw evidence (`2026-12-24T01:40Z`–`01:46Z`):
- `2026-12-24T01:40:03Z`–`01:40:24Z` `CI=true ... ./scripts/run_e2e.sh --tier full` → `skipping 'docker compose up -d' (CI/SKIP_COMPOSE set; using running services)`, `rabbitmq + redis ready`, `19 passed, 70 deselected in 21.31s` (exit `0`).
- `2026-12-24T01:42Z` `CELERY_BROKER_URL=pyamqp://guest:guest@localhost:25672// ... ./scripts/verify_setup.sh` → `verify_setup: OK` (exit `0`); `check_queues.py` connected to `localhost:25672` and printed the table above.
- `2026-12-24T01:44Z` `bash -n` loop over `scripts/*.sh` → 9/9 OK (exit `0`), `docker compose config` → OK.
- `QUEUE_TYPE=quorum` probe on RabbitMQ `4.4.0`: broker rejects `x-max-priority` on quorum queues (`PRECONDITION_FAILED - invalid arg 'x-max-priority' ... rabbit_quorum_queue`), so full quorum e2e remains an unverified boundary (`B10`); `test_dead_letter_replay` itself declares no queues and inherits `QUEUE_TYPE` from `routing.py`/topology.

### Reproduced during this review (`2026-12-24`, pre-fix; `B1`/`B7` since resolved)

| Gate / Check | Exact Command / Environment | Exit | Counts (Pass / Fail / Skip / Deselected) | Status |
|---|---|---|---|---|
| **Offline unit gate** | `python -m pytest -q -m unit` (RabbitMQ `5672` & Redis `6379` closed) | `1` | `64 passed, 1 failed, 0 skipped, 24 deselected` | **BLOCKED (`B1`)** — `test_periodic_task_is_idempotent` connects to live Redis via `periodic.py:61` → `record_execution()` |
| **Full offline collection & skip check** | `python -m pytest -q -rsx -o addopts=""` (RabbitMQ & Redis closed) | `1` | `67 passed, 1 failed, 21 skipped, 0 deselected` | **BLOCKED (`B1`, `B7`)** — confirms 89 total tests (65 `unit`, 3 unmarked in `test_results.py`, 2 `integration`, 17 `e2e`, 2 `e2e+slow`) |
| **Pytest collection (default `addopts`)** | `python -m pytest --collect-only -q` | `0` | `87 collected, 2 deselected` (`-m 'not slow'`) | **Verified now** |
| **Shell syntax & Compose validation** | `for f in scripts/*.sh; do bash -n "$f"; done` & `docker compose config` | `0` | 9/9 scripts OK; `docker compose config` OK (`shellcheck` not installed) | **Verified now** |
| **Integration suite (isolated Redis `7.4.11`)** | `CELERY_RESULT_BACKEND=redis://localhost:26379/0 python -m pytest -q -m integration -rsx` (disposable copy) | `0` | `2 passed, 0 failed, 0 skipped, 87 deselected` | **Verified now** (isolated) |
| **Full e2e + slow suite (isolated RabbitMQ `4.4.0` + Redis `7.4.11` + 4 lanes)** | `python -m pytest -m "e2e or slow" -q -rsx --timeout=180` (disposable copy, ports `25672`/`26379`) | `0` | `19 passed, 0 failed, 0 skipped, 70 deselected` | **Verified now** (isolated; re-run post-`B3`–`B6` at `01:34:58Z`–`01:35:19Z` with `-q -rsx` → `19 passed, 70 deselected`; see §7) |
| **Default suite with isolated stack up** | `CELERY_RESULT_BACKEND=redis://localhost:26379/0 python -m pytest -q -rsx --timeout=120` | `1` | `86 passed, 1 failed, 0 skipped, 2 deselected` | **DEFECT (`B7`)** — `test_result_backend_is_redis` hardcodes port `6379`; **fixed & re-verified `2026-12-24T01:21Z` (see above)** |
| **Setup verification (`/` and `celery_vhost`)** | `./scripts/verify_setup.sh` on `/` (`guest`) and on `celery_vhost` (`celery_user`) after `setup_rabbitmq.sh` | `0` / `0` | Both printed `verify_setup: OK` | **Verified now** (isolated) |
| **Single-consumer priority worker demo** | `python scripts/demo_priority.py --lane high_priority --bulk 3 --critical 2` | `0` | Observed: `critical-1:9, critical-2:9, bulk-1:1, bulk-2:1, bulk-3:1` | **Verified now** (isolated) |
| **Mutual TLS positive + negative controls** | `gen_certs.sh` + `deploy/rabbitmq.conf.example` + `openssl s_client` + Kombu `CELERY_TLS=1` | `0` | TLSv1.3 verified (`Verify return code: 0`); missing client cert → `TLSV13_ALERT_CERTIFICATE_REQUIRED`; untrusted CA → `CERTIFICATE_VERIFY_FAILED` | **Verified now** (isolated; no Compose TLS profile exists — `B9`) |
| **Independent broker/Redis oracles** | Management API (`/api/exchanges`, `/api/queues`, `/api/bindings`, `/api/permissions`), `rabbitmqctl`, direct `pika`/`amqp`, `redis-cli` (`TTL`, `CONFIG GET`) | `0` | Confirmed topology, `SETEX` TTL `3600`, volatile Redis (`save ""`, `appendonly no`), `check_queues.py` `unacked=0` bug (`B4`), `x-original-queue` absence (`B5`), `expires=` dual path, `confirm_publish` behavior | **Verified now** (isolated; pre-fix discovery of `B4`/`B5`; both fixed & re-verified `01:35Z`) |
| **Negative controls (disposable copy)** | (1) `task_acks_on_failure=True` → `test_dead_letter`; (2) drop `x-max-priority` → `test_priority_order`; (3) `nx=False` → `test_second_execution_is_noop` | `1` / `1` / `1` | All 3 cited tests failed on expected assertions when invariants were broken | **Verified now** |
| **Verbatim `./scripts/run_e2e.sh` & GitHub Actions CI** | `CI=true ... ./scripts/run_e2e.sh --tier full` against disposable containers on isolated ports (`2026-12-24T01:40Z`–`01:40:24Z`) | `0` | `19 passed, 70 deselected`; Compose skipped, protocol probes passed (`B2` fixed) | **Verified locally (CI-mode harness); live GitHub Actions run still unverified (`B10`)** |

### Dated historical evidence (`2026-11-26`, not re-run verbatim)

| Historical Artifact | Recorded Result (`2026-11-26`) | Audit Note (`2026-12-24`) |
|---|---|---|
| Fast-tier e2e run (artifact since pruned) | `10 passed, 79 deselected`, exit `0`; `dead_letter: 2` | Historical only; `dead_letter` was non-zero after fast tier. |
| Full-tier e2e run (artifact since pruned) | `19 passed, 70 deselected`, exit `0`; all 6 queues `0` | Historical only; equivalent 19 tests reproduced in isolation on `2026-12-24`. |
| TDD red/green transcript set (artifacts since pruned) | Recorded red/green transcripts across phases 0–10 | Historical only; see §6.2 for actual counts and failure reasons (several differed from original predictions). |
| Prior `PLANS.md` claim: `pytest -q -m unit` → `65 passed` | Masked by a locally running Redis on `localhost:6379` | **Contradicted offline (`B1`)** pre-fix; fails without Redis (`64 passed, 1 failed`). **Resolved `2026-12-24T01:21Z`:** offline `-m unit` now `68 passed, 21 deselected`. |

### Summary of Accepted Deviations from the Original Design (Propagated Throughout)

1. **`x-overflow: reject-publish` on `io` (not `reject-publish-dlq`).** Verified against RabbitMQ `4.4.0`: `reject-publish-dlq` on a classic queue raises `PRECONDITION_FAILED (406) ... invalid_overflow`; `reject-publish` + `confirm_publish: True` raises `amqp.exceptions.MessageNacked` on overflow.
2. **`task_acks_on_failure = False` + `task_acks_on_timeout = True` (replacing `task_acks_on_failure_or_timeout`).** In Celery `5.7.0` (`celery/app/task.py:347-349, 483-495`), `task_acks_on_failure_or_timeout` is documented deprecated for 6.0. `task_acks_on_failure=False` rejects ordinary failures without requeue (DLX → `dead_letter`). `task_acks_on_timeout=True` acknowledges hard `TimeLimitExceeded` (dropped, NOT requeued and NOT dead-lettered); with `False` Celery calls `reject(requeue=True)` (`celery/worker/request.py:610-614, 757-761`), risking a hot requeue loop. Updated & verified `2026-12-24T01:35Z` (`B6`).
3. **`task_queue_max_priority` omitted.** Setting it injects `x-max-priority` into every declared queue (`celery/app/amqp.py:130-133, 177-179`), causing `PRECONDITION_FAILED` against non-priority lanes like `default`. Priorities are declared per queue in `src/celery_app/routing.py:106-107`.
4. **`src/celery_app/topology.py` added.** Celery workers only declare/bind queues they consume; because `dead_letter` is never consumed by workers, explicit declaration is required so `celery.dlx` → `dead_letter` (`task.dead`) exists.
5. **`LANES` keyed by worker profile (`high`, `default_io`, `cpu`, `low`).** Each worker process has one prefetch multiplier and one pool; `src/celery_app/lanes.py` renders `LANES` for `scripts/start_workers.sh`.
6. **Narrower test paths in `test_priority_order` and `test_dead_letter_replay`.** `test_priority_order` uses a throw-away probe queue read with `pika.basic_get` (complemented by `scripts/demo_priority.py` for the single-consumer worker path). `test_dead_letter_replay` now sends `always_fails` through the live worker, inspects the genuine Celery protocol v2 dead letter, replays without `--target-queue` (following `x-first-death-queue` → `default`), waits for the replayed task to be re-dead-lettered, and verifies `content_encoding`, `correlation_id`, `priority`, body `[args, kwargs, embed]`, and the incremented `retries` header (`B5` fixed `2026-12-24T01:35Z`).
7. **`test_queues_empty_after_full_run` checks only consumed work lanes**, so it runs meaningfully in both `fast` (`default,io`) and `full` (all 5 work lanes) tiers.
8. **`test_countdown_expiry` accepts `REVOKED` or `PENDING`** because a live worker pulling a `countdown=5, expires=1` message revokes it worker-side (`REVOKED`, acked, not dead-lettered) rather than letting RabbitMQ expire it broker-side.

---

## 1. Goal, Non-Goals, Harness Lifecycle, and Compatibility Constraints

### Goal

Provide a runnable, test-covered reference implementation of Chapter 5 (PDF pp. 400–519): broker and Redis backend configuration, domain-modular task design and idempotency, queue/log/progress observability, priority lanes, retries and dead-lettering, result storage and workflows, multi-lane worker distribution, periodic scheduling with Beat, and security hardening (least-privilege vhost/user, mutual TLS template, Fernet payload encryption, SSRF validation, bounded `io` queue).

### As-Built Harness Lifecycle (`scripts/run_e2e.sh`)

What `./scripts/run_e2e.sh [--tier fast|full]` actually does (`scripts/run_e2e.sh:1-136`):
1. Runs `docker compose up -d` (`rabbitmq` + `celery-redis`) unless `CI=true` or `SKIP_COMPOSE=1`, then polls protocol-level AMQP/Redis readiness over the configured network address via `scripts/_common.sh` (no hardcoded container names). Local `docker exec` for RabbitMQ admin commands uses `-u rabbitmq` (`scripts/setup_rabbitmq.sh`).
2. Launches either one worker on `default,io` (`--tier fast`, `-c 2`) or all 4 lanes via `scripts/start_workers.sh` (`--tier full`); `start_worker.sh:87` declares topology via `python -m celery_app.topology`. Polls `celery -A celery_app.app inspect ping`.
3. On `--tier full`, starts `scripts/start_beat.sh` and sleeps `2s`. (Note: `tests/test_e2e.py::test_beat_fires` spawns an *additional* temporary Beat process with `CELERY_BEAT_TEST=1` and a separate temp schedule file.)
4. Runs `pytest`:
   - `fast`: `-m "e2e and not slow" -k "not priority and not dead_letter and not burst and not periodic and not chord" -q --timeout=120` (10 tests).
   - `full`: `-m "e2e or slow" -q --timeout=180` (19 tests).
5. Captures `PYTEST_STATUS=${PIPESTATUS[0]}`, dumps `scripts/check_queues.py` output into `logs/e2e/run-<stamp>-<tier>.txt`.
6. **Teardown (`cleanup` trap, `run_e2e.sh:50-64`):** stops Beat and Celery worker processes (`kill` + `pkill -f "celery -A celery_app.app worker"`). **It does NOT stop or remove `rabbitmq` or `celery-redis` containers** — they remain running for post-run inspection (contrary to the earlier §1 prose claiming it "shuts everything down"). Persistent artefacts left on disk: `logs/e2e/*`, `logs/worker.log`, `logs/lanes-*.log`, `logs/beat.log`, `logs/celerybeat-schedule`, and the Docker volume `rabbitmq_data`.

### Non-Goals (Unchanged)

- Rewriting chapters 1–8 (they stay Pika-based against `guest@localhost/`).
- Production Kubernetes manifests, RabbitMQ clustering, `django-celery-beat`, Terraform, or Prometheus/Grafana stacks.
- A production web framework or HTTP API (`api.py` was optional and is not implemented).

### Compatibility Constraints

| Constraint | Reason | As-Built Status (`2026-12-24`) |
|---|---|---|
| Chapters 1–8 keep using `guest`/`guest` on vhost `/` at `localhost:5672` | Independent Pika learning path | **Verified** (`config.py:45-53`, `docker-compose.yml:10-12`, `setup_rabbitmq.sh` leaves `/` untouched) |
| `docker-compose.yml` keeps `rabbitmq` container name and `:15672` UI | Scripts reference `RABBITMQ_CONTAINER=rabbitmq` | **Verified** (`docker-compose.yml:4,8`, `scripts/_common.sh:8`) |
| `src/celery_app` is the single canonical Celery app | Avoids shadowing by verbatim book `myapp` | **Verified** (legacy shadowing root files were removed from the project root and later pruned in workspace cleanup `2026-12-24`) |
| No unit test may require broker, Redis, or network access | Offline CI unit gate | **Verified (`B1` fixed `2026-12-24T01:21Z`)** — offline `-m unit` passes `68/68` with RabbitMQ & Redis stopped; `periodic.heartbeat` now uses injected `_redis()` for `record_execution` |

---

## 2. Project Baseline (Historical Pre-Phase 0 vs. As-Built)

### Historical Baseline (Pre-Phase 0, `2026-11-26` — archived for traceability)

Before Phase 0, `9-Celery-with-RabbitMQ/` contained only `src/celery_app/app.py` (including only `tasks.math`), `config.py` (`rpc://` backend, hard-coded `pyamqp://guest:guest@localhost//`), `tasks/math.py` (`add`, `divide`), `docker-compose.yml` (RabbitMQ only, no Redis), 7 unit + 2 e2e tests, `scripts/start_worker.sh` + `scripts/run_e2e.sh` (fixed `sleep 5`), and four shadowing root modules (`app.py`, `tasks.py`, `celeryconfig.py`, `test_task.py`).

### As-Built Inventory (`2026-12-24`)

| Area | Implemented Files | Verified Count / State |
|---|---|---|
| App & infrastructure | `src/celery_app/{app,config,routing,topology,lanes,logging,client,security,pika_connection}.py` | 9 modules; single canonical app `celery_app.app` |
| Pure core helpers | `src/celery_app/core/{idempotency,retry,timing,validation,counters}.py` | 5 modules (zero Celery imports) |
| Task catalogue | `src/celery_app/tasks/{math,system,io,data,priority,workflows,periodic}.py` | **26 registered `celery_app.*` tasks** (verified via `app.loader.import_default_modules()`) |
| Broker & backend runtime | `docker-compose.yml`, `.env.example`, `deploy/{rabbitmq.conf.example,Dockerfile}` | `rabbitmq:4-management` (`4.4.0`) + `redis:7-alpine` (`7.4.11`, `--save "" --appendonly no`); **no Compose profiles** (`B9`) |
| Operational scripts | `scripts/{_common,start_worker,start_workers,start_beat,start_flower,setup_rabbitmq,gen_certs,verify_setup,run_e2e}.sh`, `scripts/{run_task,check_queues,demo_priority,replay_dead_letter}.py` | 9 Bash scripts (all pass `bash -n`) + 4 Python CLIs |
| Tests | `tests/{conftest,helpers,test_client,test_config,test_e2e,test_helpers,test_idempotency,test_queues,test_results,test_retries,test_routing,test_security,test_tasks,test_timing}.py` | **89 total tests** (`68 unit`, `2 integration`, `17 e2e`, `2 e2e+slow`) — verified `2026-12-24T01:22Z` after `B7` fix |
| Legacy book snippets | *(removed during workspace cleanup `2026-12-24`)* | Not present |
| CI & docs | `.github/workflows/celery-e2e.yml`, `README.md`, repo root `README.md`, `.gitignore` | CI workflow skips Compose and uses protocol readiness probes (`B2` fixed `2026-12-24T01:40Z`–`01:40:24Z`) |

---

## 3. As-Built Architecture and Verified Protocol Semantics

```text
  PRODUCERS                            RABBITMQ 4.4.0 (broker, vhost "/" or "celery_vhost")
  ─────────                            ────────────────────────────────────────────────────
  run_task.py / client.py              Default exchange "" (direct, anonymous)
  (app.send_task)  ─────[Celery]─────►   routing_key = <queue_name>  (Celery direct shortcut*)
  celery beat      ─────[Celery]─────►
                                       Named exchange: celery (direct, durable) [explicit AMQP]
                                         ├─ default        rk task.default   (DLX)
                                         ├─ high_priority  rk task.high      (x-max-priority=10, DLX)
                                         ├─ low_priority   rk task.low       (x-max-priority=10, DLX)
                                         ├─ io             rk task.io        (x-max-length=10000,
                                         │                                    x-overflow=reject-publish, DLX)
                                         └─ cpu            rk task.cpu       (DLX)

                                       Named exchange: celery.dlx (direct, durable)
                                         └─ dead_letter    rk task.dead      (terminal, never consumed by workers)

  WORKER LANES (4 prefork processes)   RESULT & STATE STORE (Redis 7.4.11, VOLATILE**)
  ──────────────────────────────────   ───────────────────────────────────────────────
  high@host       -Q high_priority     Redis ◄── celery-task-meta-*  (SETEX TTL=3600s)
                  (-c 5, prefetch 1)   Redis ◄── celery_once:*       (SET NX EX idempotency keys)
  default_io@host -Q default,io        Redis ◄── celery_app:executions:*, :attempts:*, :priority_entries, :stale_executions
                  (-c 4, prefetch 2)
  cpu@host        -Q cpu               acks: late (task_acks_late=True)
                  (-c 2, prefetch 1)   normal failure / unhandled SoftTimeLimitExceeded:
  low@host        -Q low_priority        reject(requeue=False) ──► celery.dlx ──► dead_letter
                  (-c 2, prefetch 2)   hard TimeLimitExceeded (task_acks_on_timeout=True):
                                         acknowledge ──► DROPPED (NOT requeued, NOT dead-lettered)
  Flower :5555 ◄── task/worker events  (worker_send_task_events=True, task_send_sent_event=True)
```

- **\*Direct-exchange routing shortcut (verified in source + wire):** In `celery==5.7.0`, `AMQP._create_task_sender()` (`celery/app/amqp.py:586-588`) rewrites direct-exchange publishes lacking explicit `exchange` and `routing_key` to `exchange=''`, `routing_key=<queue_name>`. Wire inspection on `2026-12-24` confirmed `app.send_task("celery_app.tasks.system.ping")` arrived with `frame.exchange=''`, `frame.routing_key='default'`, and dead-lettered `always_fails` carried `x-death[0]['exchange'] == ''`, `routing-keys == ['default']`. The named `celery` exchange and `task.*` bindings declared by `topology.py` remain valid for explicit AMQP publishers.
- **\*\*Redis volatility (verified via `redis-cli CONFIG GET`):** `docker-compose.yml:28` starts Redis with `--save "" --appendonly no` (`appendonly=no`, `save=""`). Results, chords, execution counters, and `celery_once:*` idempotency keys **do not survive a Redis restart** (only RabbitMQ broker restarts).

### Verified Framework & Protocol Semantics (`celery==5.7.0`, `kombu==5.7.0`, `amqp==5.4.2`, RabbitMQ `4.4.0`, Redis `7.4.11`)

| Mechanism | Verified Behavior (Pinned Source + Live Oracle `2026-12-24`) | Exact Boundary / Untested Edge |
|---|---|---|
| **Task `expires=`** | **Dual mechanism:** `celery/app/base.py:1155-1177` + `kombu/messaging.py:337-338` writes AMQP `properties['expiration']` in ms (`'10000'` verified on wire for `expires=10`), AND `AMQP.as_task_v2()` (`celery/app/amqp.py:421`) writes `headers['expires']` (ISO-8601). **Path A (unconsumed past TTL):** RabbitMQ expires at queue head and dead-letters to `dead_letter` (`x-first-death-reason: 'expired'`, Redis state stays `PENDING` — verified live). **Path B (consumed by live worker before TTL, e.g., `countdown=5, expires=1`):** worker holds in ETA timer, `Request.maybe_expire()` (`celery/worker/request.py:415-421`) → `_announce_revoked()` (`:464-475`) marks Redis `REVOKED` and calls **`self.acknowledge()`** — `dead_letter` stays `0` (verified live). | Broker-side TTL on classic queues only expires messages once they reach the **head** of the queue (head-of-line blocking behind a longer-TTL message). `test_countdown_expiry` exercises **Path B only**, not broker-side DLX expiry. |
| **Redis `result_expires = 3600`** | `RedisBackend._set()` (`celery/backends/redis.py:816-825`) executes `pipe.setex(key, expires, value)` directly. `RedisBackend.cleanup()` inherits `BaseBackend.cleanup()` (`celery/backends/base.py:1004-1005`), which is a **no-op**. Verified live: `redis-cli TTL celery-task-meta-audit-ttl-check` returned `3600` immediately with **no Beat running**. | Not coupled to Beat or `celery.backend_cleanup` (earlier §5 text was wrong). Results are still lost on Redis restart due to `--save "" --appendonly no`. |
| **Publisher confirms (`confirm_publish: True`)** | Enables AMQP confirm mode on the channel (`amqp/channel.py:1696-1713`). On classic `io` queue overflow (`x-overflow: reject-publish`), RabbitMQ `4.4.0` sends `basic.nack` and `py-amqp` raises `amqp.exceptions.MessageNacked` (verified live). On an **unroutable** publish (`exchange='celery'`, `routing_key='no.such.key'`), `mandatory` defaults to `False` (`amqp/channel.py:1696`): RabbitMQ sends `basic.ack` and **silently drops** the message (`returned=[]`, no exception — verified live). With `mandatory=True`, RabbitMQ emits `basic.return` (`312 NO_ROUTE`) before `basic.ack`, still raising no exception unless a `basic_return` handler or Alternate Exchange is installed (verified live). | Does **not** raise on unroutable messages: default `mandatory=False` means the broker acks and silently drops them (`config.py:152-158` comment corrected `2026-12-24T01:35Z` — `B6`). Does **not** prevent loss if the producer crashes before receiving confirm or on non-durable queues. |
| **`task_acks_late`, `task_acks_on_failure`, `task_acks_on_timeout`, `task_reject_on_worker_lost`** | In `celery/worker/request.py:751-768`: with `task_acks_late=True` and `task_acks_on_failure=False`, normal task exceptions and unhandled `SoftTimeLimitExceeded` (`isinstance(SoftTimeLimitExceeded(), TimeLimitExceeded)` is `False`) execute `self.reject(requeue=False)` → RabbitMQ dead-letters to `celery.dlx` → `dead_letter` (verified live + negative control). **Hard `TimeLimitExceeded`** with `task_acks_on_timeout=True` executes **`self.acknowledge()`** (`request.py:610-614, 751-768`), dropping the message (not requeued, not dead-lettered; `B6` fixed `2026-12-24T01:35Z`). `WorkerLostError` with `task_reject_on_worker_lost=True` executes `self.reject(requeue=True)` unless `SUCCESS` is already stored (`request.py:716-724`). | **Untested failure boundaries (`B10`):** child `SIGKILL` / `WorkerLostError` redelivery and the hard `TimeLimitExceeded` runtime path were not runtime-probed; `test_soft_time_limit` hits `SoftTimeLimitExceeded` (`2s`), not hard `time_limit` (`5s`). |
| **Idempotency (`core/idempotency.py::once`)** | Single Redis `SET celery_once:<key> 1 NX EX <ttl>` (`idempotency.py:55`). Prevents duplicate work within `ttl` seconds when callers check `once()` before side effects and share the same live Redis instance. | **Not "exactly once":** vulnerable to Redis restart (`--save "" --appendonly no`), crash between claiming `once()` and completing the side effect (or vice versa), and redelivery after TTL expiry. |
| **Beat `PersistentScheduler`** | `PersistentScheduler.persistence` is Python's `shelve` (`celery/beat.py:583-584`); stores last-run timestamps locally in `logs/celerybeat-schedule`, **not** in Redis. | Local file only; deleting it resets schedule history. Running two Beat processes duplicates publishes (note: `run_e2e.sh --tier full` runs a Beat process while `test_beat_fires` spawns a second temporary Beat process). |

---

## 4. RabbitMQ Topology and Message Contract (As-Built)

Verified independently on `2026-12-24` against RabbitMQ `4.4.0` Management HTTP API (`/api/exchanges/%2f`, `/api/queues/%2f`, `/api/bindings/%2f`) after `python -m celery_app.topology` (`src/celery_app/routing.py:51-128`, `src/celery_app/topology.py:25-60`).

### Exchanges

| Exchange | Type | Durable | Purpose | Verified (`2026-12-24`) |
|---|---|---|---|---|
| `celery` | `direct` | `True` | Declared work exchange for explicit AMQP bindings (Celery's own `send_task` shortcuts to `""` on direct exchanges). | Management API `/api/exchanges/%2f` |
| `celery.dlx` | `direct` | `True` | Dead-letter target for rejected (`requeue=False`) and broker-expired messages. | Management API `/api/exchanges/%2f` |

### Queues

| Queue | Binding (`exchange` → `routing_key`) | Declared `queue_arguments` (`QUEUE_TYPE=classic`) | Consuming Lane | Purpose |
|---|---|---|---|---|
| `default` | `celery` → `task.default` | `x-queue-type: classic`, DLX pair | `default_io` (`-c 4`, prefetch `2`) | General tasks; fallback route for unrouted tasks |
| `high_priority` | `celery` → `task.high` | `x-queue-type: classic`, `x-max-priority: 10`, DLX pair | `high` (`-c 5`, prefetch `1`) | Urgent tasks (`priority.critical_task`) |
| `low_priority` | `celery` → `task.low` | `x-queue-type: classic`, `x-max-priority: 10`, DLX pair | `low` (`-c 2`, prefetch `2`) | Bulk/scheduled tasks (`priority.bulk_task`; Beat `cleanup`, `daily_report` via `options.queue`) |
| `io` | `celery` → `task.io` | `x-queue-type: classic`, `x-max-length: 10000`, `x-overflow: reject-publish`, DLX pair | `default_io` (`-c 4`, prefetch `2`) | Bounded I/O lane (`io.send_email`, `io.process_image` only; `fetch_url` & `decrypt_and_process` route to `default`) |
| `cpu` | `celery` → `task.cpu` | `x-queue-type: classic`, DLX pair | `cpu` (`-c 2`, prefetch `1`) | CPU-bound tasks (`data.transform_data`, `data.aggregate`) |
| `dead_letter` | `celery.dlx` → `task.dead` | `x-queue-type: classic` (no DLX) | None (manual `replay_dead_letter.py`) | Terminal failure & broker-expiry inspection queue |

`DLX pair` = `x-dead-letter-exchange: celery.dlx`, `x-dead-letter-routing-key: task.dead` (`src/celery_app/routing.py:71-80`).

Operational topology rules:
- **Single source of truth:** `CELERY_QUEUES` in `src/celery_app/routing.py:104-128`. Queue arguments are immutable after declaration; changing `QUEUE_TYPE` (`classic` ↔ `quorum`) or `x-max-priority` requires deleting the queue first (`PRECONDITION_FAILED`).
- **Explicit declaration:** `python -m celery_app.topology` is invoked by `scripts/start_worker.sh:87` so `dead_letter` and its `celery.dlx` binding exist even though no worker consumes `dead_letter`.
- **Priority scope:** RabbitMQ orders messages by `priority` (`0–10` here; **higher number = higher priority**) only *within* a queue declaring `x-max-priority` and only among un-prefetched messages. Cross-queue ordering is not guaranteed; lane isolation comes from separate worker processes.
- **Quorum opt-in:** `QUEUE_TYPE=quorum` sets `x-queue-type: quorum` on all 6 queues (`routing.py:85,126`), but the full e2e suite has **not** been verified under `QUEUE_TYPE=quorum` (`B10`): RabbitMQ `4.4.0` rejects `x-max-priority` on quorum queues (verified `2026-12-24T01:43Z`). `test_dead_letter_replay` declares no queues and therefore respects `QUEUE_TYPE` by inheriting declarations from `routing.py`/topology (`B8` fixed `2026-12-24`).

### Message Contract (Celery Protocol v2, Verified on Wire `2026-12-24`)

| Field | Wire Location | As-Built Behavior |
|---|---|---|
| `id` / `correlation_id` | AMQP `headers["id"]` & `properties.correlation_id` | UUID assigned by Celery (`content_type="application/json"`, `content_encoding="utf-8"`, `delivery_mode=2`). |
| `task` | AMQP `headers["task"]` | Canonical task name, e.g. `celery_app.tasks.math.add`. |
| `args` / `kwargs` / `embed` | AMQP JSON body `[args, kwargs, embed]` | JSON-only (`accept_content = ["json"]` blocks pickle). |
| `priority` | AMQP `properties.priority` | Integer `0–255`, effective up to queue `x-max-priority` (`10`); higher = more urgent; ignored on queues without `x-max-priority`. |
| `expires` / `expiration` | AMQP `properties.expiration` (ms string) **and** `headers["expires"]` (ISO-8601) | Broker expires & dead-letters if unconsumed past TTL; live worker revokes (`REVOKED`) and **acks** (no DLQ) if already fetched/in ETA timer. |
| `retries` | AMQP `headers["retries"]` | Incremented by `self.retry` (and by `replay_dead_letter.py`). |
| `x-death` / `x-first-death-queue` | AMQP `headers` (added by RabbitMQ on dead-letter) | Verified live on `always_fails`: `x-first-death-reason='rejected'`, `x-first-death-queue='default'`, `x-death[0]['queue']='default'`. RabbitMQ never sets `x-original-queue`; `replay_dead_letter.py` now reads `x-first-death-queue` (fallback `x-death[0]['queue']`) — `B5` fixed `2026-12-24T01:35Z`. |
| Custom headers | AMQP `headers` (`--headers` in `run_task.py`) | `correlation_id` is read by `logging.py:104-107`. Planned headers `x-tenant` and `x-payload-key` are **not implemented** in `src/`. |

---

## 5. Configuration Matrix and Repository Layout (As-Built)

### 5.1 Implemented Settings (`src/celery_app/config.py`, `routing.py`, `logging.py`, `scripts/`)

| Setting / Knob | Actual Location | As-Built Value | Chapter (PDF) | Notes / Caveats |
|---|---|---|---|---|
| `broker_url` | `config.py:26-53, 97` | `CELERY_BROKER_URL` or built from `RABBITMQ_*` (`pyamqp://guest:guest@localhost:5672//`; `amqps://...:5671/...` if `CELERY_TLS=1`) | 5.1, 5.2, 5.10 (pp. 405, 412, 509) | Preserves chapters 1–8 defaults; `redacted_broker_url()` masks password for banners. |
| `broker_use_ssl` | `config.py:61-78, 100` | `None` (plaintext) or mutual-TLS dict (`ca_certs`, `certfile`, `keyfile`, `cert_reqs=CERT_REQUIRED`) when `CELERY_TLS=1` | 5.10 (p. 510) | Verified live with `deploy/rabbitmq.conf.example` + `gen_certs.sh` on `2026-12-24`. |
| `result_backend` | `config.py:23, 103` | `CELERY_RESULT_BACKEND` (default `redis://localhost:6379/0`) | 5.2, 5.7 (pp. 414, 475) | Redis runs volatile in `docker-compose.yml:28`. |
| `task_serializer` / `result_serializer` / `accept_content` | `config.py:107-109` | `"json"` / `"json"` / `["json"]` | 5.2, 5.10 (pp. 414, 513) | Blocks pickle deserialization. |
| `timezone` / `enable_utc` | `config.py:112-113` | `"UTC"` / `True` | 5.9 (p. 498) | Tested by `test_beat_timezone_is_utc`. |
| `task_acks_late` | `config.py:117` | `True` | 5.6, 5.8 (p. 460) | Ack after execution. |
| `task_reject_on_worker_lost` | `config.py:118` | `True` | 5.6 (p. 460) | Requeues on `WorkerLostError` unless `SUCCESS` stored; SIGKILL path untested (`B10`). |
| `task_acks_on_failure` / `task_acks_on_timeout` | `config.py:120-130` | `False` / `True` | 5.6 (p. 460) | `task_acks_on_failure=False` dead-letters normal failures (`reject(requeue=False)`); `task_acks_on_timeout=True` acknowledges hard timeouts (dropped, neither requeued nor dead-lettered; `B6` fixed `2026-12-24T01:35Z`). |
| `worker_prefetch_multiplier` | `config.py:127` & `routing.py:178-185` | `1` global; overridden per lane via CLI (`high`: 1, `default_io`: 2, `cpu`: 1, `low`: 2) | 5.4, 5.8 (pp. 446, 492) | Passed via `start_workers.sh:58` (`--prefetch-multiplier`). |
| `task_soft_time_limit` / `task_time_limit` | `config.py:131-132`, `tasks/system.py:45-46` | Global `30s` / `60s`; `slow_task` overrides `2s` / `5s` | 5.2, 5.8, 5.9 (pp. 416, 491, 503) | `test_soft_time_limit` proves `2s` soft limit only. |
| `result_expires` / `result_extended` / `task_track_started` | `config.py:135-137` | `3600` / `True` / `True` | 5.7 (pp. 478, 487) | `result_expires` enforced by Redis `SETEX`, not Beat. |
| `worker_send_task_events` / `task_send_sent_event` | `config.py:141-142` | `True` / `True` | 5.4 (p. 448) | Required for Flower / `celery events`. |
| `broker_connection_retry_on_startup` | `config.py:145` | `True` | 5.2 (p. 414) | Survives broker startup race. |
| `broker_transport_options` | `config.py:152-158` | `{"confirm_publish": True}` | 5.2, 5.6, 5.10 | Raises `MessageNacked` on `io` overflow; does **not** raise on unroutable (AMQP 0-9-1 `mandatory=False`, now documented in `config.py`; `B6` fixed `2026-12-24T01:35Z`). |
| `task_default_queue` / `task_queues` / `task_routes` | `config.py:154-156` | `DEFAULT_QUEUE` (`"default"`), `CELERY_QUEUES`, `CELERY_ROUTES` | 5.5, 5.8 (pp. 451, 489) | Imported from `routing.py`. |
| `task_default_priority` | `config.py:165` | `5` | 5.5 (p. 453) | Effective only on queues with `x-max-priority`. |
| `beat_schedule` (`BEAT_SCHEDULE`) | `config.py:197-227` | `heartbeat` (30s, `default`, expires 25), `cleanup` (`*/15` min, `low_priority`, expires 600), `daily-report` (00:00 UTC, `low_priority`, expires 3600), optional `test-tick` (2s when `CELERY_BEAT_TEST=1`) | 5.9 (pp. 498–502) | `PersistentScheduler` uses `logs/celerybeat-schedule`. |
| Worker recycling (`MAX_TASKS_PER_CHILD`) | `routing.py:152`, `lanes.py:25`, `start_worker.sh:37,62`, `deploy/Dockerfile:25` | `100` (CLI `--max-tasks-per-child=100`, **not** set as `worker_max_tasks_per_child` in `config.py`) | 5.5, 5.8 (p. 458) | Verified active in `inspect stats` (`"max-tasks-per-child": 100`). |
| `worker_log_format` & signal hooks | `logging.py:24-29, 161-190` | `WORKER_LOG_FORMAT` set on `app.conf.worker_log_format`, `TASK_LOG_FORMAT` set on `app.conf.worker_task_log_format`; signals `prerun`/`postrun`/`failure`/`retry` connected | 5.4 (p. 447) | Celery 5.7.0 reads `worker_task_log_format` (`celery/app/log.py:59`), verified directly via `Logging(app).task_format`; `B3` fixed `2026-12-24T01:35Z`. |

### 5.2 Planned Settings, Headers, and Services NOT Implemented (`B9`)

The following items appeared in the original plan (§5 / §6 / §9) but **do not exist** in this checkout:
- `task_annotations` (per-task rate limits such as `send_email: 20/m`): absent from `src/celery_app/`.
- `broker_heartbeat`: absent from `config.py` (Celery `5.7.0` default is `120`s, not `30`s).
- `broker_pool_limit`: absent from `config.py` (Celery `5.7.0` default is `10`).
- `worker_log_level`: **does not exist in Celery `5.7.0`** (`celery.app.defaults`); log level is configured via CLI `--loglevel` (`CELERY_LOG_LEVEL`) and `logging.py:42-56`.
- `docker-compose.yml` profiles (`flower`, `worker`, `TLS`): `docker-compose.yml` defines only `rabbitmq` and `redis` (no profiles, no port `5671` mapping, no `worker` or `flower` services; `deploy/Dockerfile` references a `"docker"` profile that does not exist).
- Optional HTTP adapter `src/celery_app/api.py`, custom headers `x-tenant` / `x-payload-key`, and `ephem` solar schedule dependency: not implemented.

### 5.3 Actual Repository Layout (`2026-12-24`)

```text
9-Celery-with-RabbitMQ/
├── PLANS.md                       # this document (audited 2026-12-24)
├── README.md                      # quickstart, architecture, task catalogue, errata
├── docker-compose.yml             # rabbitmq (5672, 15672) + celery-redis (6379, volatile)
├── .env.example                   # documented env defaults
├── pyproject.toml                 # pinned runtime deps + pytest config (addopts="-m 'not slow'")
├── requirements.txt               # pinned runtime + pytest==9.2.0 + pytest-timeout==2.4.0
├── src/celery_app/
│   ├── app.py                     # single canonical Celery app + logging.install(app)
│   ├── config.py                  # env-driven settings + BEAT_SCHEDULE
│   ├── routing.py                 # CELERY_QUEUES, CELERY_ROUTES, LANES, MAX_TASKS_PER_CHILD
│   ├── topology.py                # explicit exchange/queue/binding declaration CLI
│   ├── lanes.py                   # prints LANES table for scripts/start_workers.sh
│   ├── logging.py                 # dictConfig + task_prerun/postrun/failure/retry hooks
│   ├── client.py                  # submit, wait, wait_progress, status, revoke, forget
│   ├── security.py                # Fernet encrypt/decrypt (no Celery import)
│   ├── pika_connection.py         # shared pika URL/TLS resolution (CELERY_BROKER_URL/CELERY_TLS)
│   ├── core/
│   │   ├── counters.py            # Redis execution counters (used by burst/Beat/periodic)
│   │   ├── idempotency.py         # Redis SET NX EX once() helper
│   │   ├── retry.py               # exponential backoff() with cap + optional full jitter
│   │   ├── timing.py              # @timed decorator (used in tasks/io.py::process_image)
│   │   └── validation.py          # ValidationError + ensure_* helpers
│   └── tasks/
│       ├── math.py                # add, divide
│       ├── system.py              # ping, echo, slow_task, progress_task, fail_then_succeed, always_fails, stale_task
│       ├── io.py                  # send_email, process_image, fetch_url, decrypt_and_process
│       ├── data.py                # fetch_data, transform_data, store_data, aggregate, run_pipeline
│       ├── priority.py            # critical_task, normal_task, bulk_task
│       ├── workflows.py           # summarize, run_chord (group/chord helpers)
│       └── periodic.py            # heartbeat, cleanup, daily_report
├── scripts/
│   ├── _common.sh                 # wait_for_broker, wait_for_redis, wait_for_workers
│   ├── start_worker.sh            # single worker launcher + topology declaration + logs/worker.log
│   ├── start_workers.sh           # launches all 4 LANES via python -m celery_app.lanes
│   ├── start_beat.sh              # Beat launcher with PID-file guard + logs/celerybeat-schedule
│   ├── start_flower.sh            # Flower UI (--port=5555 --persistent --db=logs/flower.db)
│   ├── check_queues.py            # passive queue_declare per queue (messages + consumers)
│   ├── run_task.py                # CLI producer + --status/--revoke/--forget
│   ├── demo_priority.py           # single-consumer priority ordering demo
│   ├── replay_dead_letter.py      # dead_letter replay CLI (first-death queue, properties, confirms)
│   ├── setup_rabbitmq.sh          # creates celery_vhost, celery_user, permissions, DLX policy
│   ├── gen_certs.sh               # generates self-signed CA/server/client certs for mTLS
│   ├── verify_setup.sh            # 4-step end-to-end smoke check (honours CELERY_TLS / CELERY_BROKER_URL)
│   └── run_e2e.sh                 # fast|full e2e harness (leaves containers running)
├── deploy/
│   ├── rabbitmq.conf.example      # plaintext 5672 + mutual TLS 5671 template
│   └── Dockerfile                 # optional worker container image
├── logs/                          # gitignored runtime output (only .gitkeep retained after cleanup)
└── tests/                         # 12 test modules (89 tests) + conftest.py + helpers.py
```

---

## 6. Phased Implementation Status & Historical TDD Record

### 6.0 Historical TDD Protocol (`2026-11-26`)

Phases 0–10 were originally executed under a red → green → refactor protocol recording red/green transcripts (since pruned during workspace cleanup; audit summary retained in §6.2). The original rules required an observed failure before implementation, real behavioral assertions (not infrastructure/typo errors), and zero skipped/xfailed tests. Section 6.2 audits the recorded transcripts against those rules without rewriting history.

### 6.1 Phase Completion Ledger (Reconciled to As-Built Codebase `2026-12-24`)

- **Phase 0 — Foundations, dependencies, hygiene (5.1, 5.2):**
  - [x] Pinned `redis==8.2.0`, `flower==2.2.0`, `cryptography==50.0.2`, `pika==1.4.4`, `celery==5.7.0` in `pyproject.toml` and `requirements.txt` (plus `pytest==9.2.0`, `pytest-timeout==2.4.0`).
  - [x] Added `redis` (`redis:7-alpine`, `celery-redis`, `6379:6379`, healthcheck) to `docker-compose.yml` (volatile flags `--save "" --appendonly no`).
  - [x] Env-driven `config.py` (`build_broker_url()`, `CELERY_RESULT_BACKEND`, `QUEUE_TYPE`, `CELERY_TLS`) + `.env.example`.
  - [x] Moved legacy shadowing root modules out of the project root (later pruned during workspace cleanup); configured `pythonpath = ["src"]` and markers in `pyproject.toml`; added `tests/helpers.py` (dead trailing lines `226-231` removed in `2026-12-24` `B7` fix).
- **Phase 1 — Broker and backend verified end to end (5.1, 5.2):**
  - [x] `tasks/system.py` (`ping`, `echo`), `client.py` (`submit`, `wait`), `routing.py`, `scripts/run_task.py`, `scripts/verify_setup.sh` (note: `verify_setup.sh` declares queues inline via Kombu rather than `celery_app.topology`, calls `check_queues.py` at the end, and honours `CELERY_TLS` / `CELERY_BROKER_URL` — `B8` fixed `2026-12-24`).
- **Phase 2 — Task design and code structure (5.3):**
  - [x] Split tasks into `io.py`, `data.py`, `workflows.py`, `priority.py`, `periodic.py`; kept `math.py`; extracted `core/validation.py` and `core/idempotency.py` (`once()`).
  - [x] `tasks/data.py`: `fetch_data` → `transform_data` → `store_data` + `build_pipeline`/`run_pipeline` (`fetch_data.si(seed)` immutable).
  - [x] `tasks/workflows.py`: `build_group`, `build_chord`, `summarize`, `run_chord`.
- **Phase 3 — Observability (5.4):**
  - [x] `scripts/check_queues.py` (fresh channel per queue; reports `messages` + `consumers` only — always-zero `unacked` column removed `B4` fixed `2026-12-24T01:35Z`), `core/timing.py` (`@timed`, applied only in `tasks/io.py::process_image`, not `tasks/data.py`; `logging.py::on_task_postrun` also logs `elapsed_ms`), `tasks/system.py` (`slow_task`, `progress_task`), `client.wait_progress()`, `logging.py` (sets `worker_log_format` and `worker_task_log_format` — `B3` fixed `2026-12-24T01:35Z`), `scripts/start_flower.sh`.
- **Phase 4 — Priority lanes (5.5):**
  - [x] `routing.py` (`CELERY_QUEUES`, `CELERY_ROUTES`, `queue_for`, `priority_for`, `MAX_PRIORITY = 10`); `tasks/priority.py`; `scripts/demo_priority.py` (refuses to run if another consumer is attached unless `--force`); `scripts/start_worker.sh` CLI flags.
  - [ ] *Deviated/omitted:* `demo_priority.py` and `test_priority_order` do **not** share a publish helper; `CELERY_ROUTES` routes `io.send_email` & `io.process_image` to `io` (not `io.*` — `fetch_url` and `decrypt_and_process` fall back to `default`).
- **Phase 5 — Retries, failure handling, dead-lettering (5.6):**
  - [x] `core/retry.py::backoff()`, `tasks/system.py` (`fail_then_succeed`, `always_fails`, `stale_task`), `task_acks_late=True`, `task_acks_on_failure=False`, `task_acks_on_timeout=True` (hard timeouts acked/dropped instead of requeued — `B6` fixed `2026-12-24T01:35Z`), DLX args on all 5 work queues, `topology.py`, `scripts/replay_dead_letter.py` (reads `x-first-death-queue` / `x-death[0]['queue']`, preserves `content_encoding`/`correlation_id`/`priority`, confirms publish before ack — `B5` fixed `2026-12-24T01:35Z`), `scripts/setup_rabbitmq.sh` DLX fallback policy (note: pattern `".*"` also matches `dead_letter`).
- **Phase 6 — Results, status, workflows (5.7):**
  - [x] `result_extended = True`, `task_track_started = True`, `client.py` (`status()`, `revoke()`, `forget()`), `run_task.py` (`--status`, `--revoke`, `--forget`, `--terminate`), SQLite alternative documented in `README.md`.
  - [ ] *Deviated:* `client.wait()` polls `AsyncResult.ready()` directly rather than delegating to `status()`; `test_results.py` originally omitted `@pytest.mark.unit` on 3 pure-logic tests (**fixed `2026-12-24` — `B7` resolved**).
- **Phase 7 — Distributing across workers and hosts (5.8):**
  - [x] `routing.py::LANES` + `lanes.py` + `scripts/start_workers.sh` (4 lanes, `--max-tasks-per-child=100`); `deploy/Dockerfile`; per-task limits on `slow_task` (`2s`/`5s`).
  - [ ] *Omitted:* No `worker` service in `docker-compose.yml` (`B9`); `start_workers.sh` does not call `wait_for_workers` (only `run_e2e.sh` does); `test_burst_all_succeed_once` sends **20** tasks (10 `io` + 10 `cpu`), not 50.
- **Phase 8 — Periodic tasks with Beat (5.9):**
  - [x] `config.py::BEAT_SCHEDULE` (`heartbeat`, `cleanup`, `daily-report`, optional `test-tick` via `CELERY_BEAT_TEST=1`) with helpers `every`, `every_minutes`, `daily_at`; `tasks/periodic.py` (**defect `B1` fixed `2026-12-24`**: `heartbeat` now calls `record_execution(..., client=_redis())` so the unit test stays offline); `scripts/start_beat.sh` (PID guard + `logs/celerybeat-schedule`).
- **Phase 9 — Security and abuse resistance (5.10):**
  - [x] `scripts/setup_rabbitmq.sh` (`celery_vhost`/`celery_user`), `deploy/rabbitmq.conf.example`, `scripts/gen_certs.sh`, `config.py::build_broker_use_ssl()`, `security.py` (Fernet, no Celery import), `tasks/io.py` (`fetch_url` HTTPS + host allow-list, `decrypt_and_process`, `send_email` validation), bounded `io` queue (`x-max-length: 10000`, `x-overflow: reject-publish`).
  - [ ] *Omitted (`B9`):* No Compose TLS profile (`5671` not published in `docker-compose.yml`), no `task_annotations` rate limits, no `x-payload-key` header in `tasks/io.py`.
- **Phase 10 — One-command harness, CI, documentation (5.1–5.10):**
  - [x] `scripts/run_e2e.sh` (`--tier fast|full`), `scripts/_common.sh` (protocol readiness probes, CI compose opt-out), `tests/conftest.py` skip guards (`B7` `or` vs `and` caveat fixed `2026-12-24` — now checks `not redis_ok`), `.github/workflows/celery-e2e.yml` (**`B2` fixed & verified `2026-12-24T01:40Z`–`01:40:24Z`**), `README.md`, repo-root `README.md`, `.gitignore`.
  - [ ] *Deviated:* `run_e2e.sh` leaves containers up instead of tearing them down; `README.md` command table is hand-maintained (not generated).

### 6.2 Historical TDD Transcript Audit (`2026-11-26`; transcripts since pruned)

| Phase | Actual red run | Actual green run | Historical Fidelity Notes |
|---|---|---|---|
| **0** | `10 failed` (`test_config.py` ×6, `test_helpers.py` ×4) | `10 passed` | Original §6 predicted 5 tests; 10 were written. Valid red (AssertionError/AttributeError/ModuleNotFoundError). |
| **1** | `5 failed, 7 passed` (unit) + `1 failed` (`test_echo`, unregistered task) | `12 passed` + `3 passed` | Valid red on missing modules & unregistered `echo`. |
| **2** | `7 failed, 9 passed` (`ModuleNotFoundError`) | `16 passed` | Valid red. |
| **3** | `8 failed, 19 passed` (unit) + `3 failed, 3 deselected` (e2e) | `27 passed` (unit); e2e hit RabbitMQ 4 `transient_nonexcl_queues` error, then `1 failed, 2 passed`, then `3 passed, 3 deselected` | `test_progress` red failed on `TypeError: NoneType` (fixture/return) rather than `AsyncResult.info`. |
| **4** | `7 failed, 1 passed` (`test_routing.py` + `test_priority_order`) | `8 passed` | **Imperfect red:** `test_unknown_task_falls_back_to_default_lane` passed immediately; `test_priority_order` failed on **`NameError: name 'broker_app' is not defined`** (typo), not the predicted FIFO ordering failure. |
| **5** | `5 failed` (unit) + `4 failed, 7 deselected` (e2e) | `1 failed, 3 passed` (`test_countdown_expiry` got `REVOKED`), then `4 passed, 7 deselected` | **Imperfect e2e red:** 3 of 4 e2e tests (`test_retry_then_success`, `test_dead_letter`, `test_countdown_expiry`) failed on stale broker **`PreconditionFailed`**, not behavioral assertions. |
| **6** | `5 failed` (`test_results.py`) + `2 failed, 11 deselected` (e2e) | `5 passed, 2 warnings` + `2 passed, 11 deselected` | Valid red (`AttributeError`, `STARTED` not observed, `ModuleNotFoundError`). |
| **7** | `2 failed, 7 deselected` (unit) + `1 failed, 14 deselected` (`test_burst_all_succeed_once`) | `1 passed` + `1 passed` (`test_soft_time_limit`) | **`test_soft_time_limit` has no recorded red run** in the historical red transcript. |
| **8** | `2 failed` (`test_config.py`) + `1 failed` (`test_periodic_task_is_idempotent`) + `1 failed` (`test_periodic_retry`) | `1 failed, 25 passed` → `1 passed` → `test_beat_fires` failed (`0 time(s)`) → `1 passed` | `test_beat_fires` was omitted from the historical red transcript, but its failing run (`Beat fired 0 time(s)`) is preserved in the green transcript. |
| **9** | `11 failed, 19 passed` (`test_security.py`, `test_config.py`, `test_routing.py`) | `30 passed` | Valid red. |
| **10** | `1 failed, 1 passed, 17 deselected` + `exit=1` (`run_e2e.sh --tier full`) | `2 passed` + fast `10 passed, 79 deselected` + full `19 passed, 70 deselected` | **Imperfect red:** `test_queues_empty_after_full_run` failed on stale `io` queue `PreconditionFailed` (`x-max-length`), and `test_dead_letter_only_holds_intentional_failures` **passed on first run**. |

---

## 7. Acceptance Criteria & Claim-to-Evidence Ledger (Definition of Done)

Every criterion records its implementation pointer, primary source, verification oracle, **exact path proven**, and status as of `2026-12-24`.

| # | Criterion | Implementation (`file:line`) | Verification Oracle / Command | Exact Path Proven & Boundary | Status (`2026-12-24`) |
|---|---|---|---|---|---|
| 1 | `docker compose up -d` yields healthy `rabbitmq` and `redis` | `docker-compose.yml:1-37` | `docker compose config` (static); isolated `rabbitmq:4-management` (`4.4.0`) + `redis:7-alpine` (`7.4.11`) started & checked | Compose YAML valid and both images healthy; verbatim `docker compose up -d` not run on host to protect shared `rabbitmq` container/volume. Redis is volatile (`--save "" --appendonly no`). | **Verified (config + isolated images)**; host `compose up` **unverified (`B10`)** |
| 2 | `./scripts/run_e2e.sh --tier full` exits 0 from a clean checkout (and CI) | `scripts/run_e2e.sh:1-136`, `.github/workflows/celery-e2e.yml:1-70` | `CI=true ... ./scripts/run_e2e.sh --tier full` against disposable RabbitMQ `4.4.0`/Redis `7.4.11` on isolated ports (`2026-12-24T01:40:03Z`–`01:40:24Z`); historical full-tier log (`19 passed, 70 deselected`, artifact since pruned) | CI path skips `docker compose up -d`, uses protocol AMQP/Redis readiness probes (no container names), and all `19 passed, 70 deselected`; host `run_e2e.sh` still leaves containers running by design. Live GitHub Actions run remains unverified (`B10`). | **Verified locally in CI mode (`B2` resolved)** |
| 3 | Tasks route to `high_priority`/`default`/`io`/`cpu`/`low_priority` as declared | `src/celery_app/routing.py:104-148, 189-193` | `tests/test_routing.py` (`9 passed` unit) + Management API `/api/queues`, `/api/bindings` | Unit routing table + live broker declarations verified. Note: `io.fetch_url` & `io.decrypt_and_process` route to `default`, not `io`; periodic `cleanup`/`daily_report` route to `low_priority` only via `BEAT_SCHEDULE` `options.queue`. | **Verified now** (`unit` + `broker-level`) |
| 4 | Higher-priority tasks are dequeued before bulk tasks in the same queue | `routing.py:106-107`, `tasks/priority.py:54-72`, `scripts/demo_priority.py` | `tests/test_e2e.py::test_priority_order` (passed + neg. control) + `scripts/demo_priority.py --lane high_priority --bulk 3 --critical 2` (exit `0`) | `test_priority_order` proves **broker-level** `x-max-priority` delivery on a throw-away probe queue via `pika.basic_get`. `demo_priority.py` proves **full single-consumer worker** path (`critical-1, critical-2` before `bulk-1..3`). Multi-consumer / prefetched ordering is not guaranteed. | **Verified now** (`broker-level` + `full-worker e2e` via `demo_priority.py`) |
| 5 | Task failing twice then succeeding reports `SUCCESS` with 3 attempts | `tasks/system.py:131-158`, `core/retry.py:23-52` | `tests/test_retries.py` (4 unit passed) + `tests/test_e2e.py::test_retry_then_success` (passed) | Full publish → worker retry (`self.retry` + jittered backoff) → Redis attempt counter → `SUCCESS` (`attempts == 3`). | **Verified now** (`unit` + `full-worker e2e`) |
| 6 | Permanently failing task is nacked and lands in `dead_letter` | `config.py:117,129-130`, `routing.py:71-80,121-127`, `topology.py`, `tasks/system.py:161-169` | `tests/test_e2e.py::{test_dead_letter,test_dead_letter_replay}` (passed + neg. control flipping `task_acks_on_failure=True` → failed) + direct `pika` `x-death` inspection | Full worker path verified for normal failure (`x-first-death-reason='rejected'`, `x-first-death-queue='default'`). Replay test now verifies a real worker-rejected Celery v2 message returns via `x-first-death-queue` with properties preserved and `retries` bumped (`B5` fixed `2026-12-24T01:35Z`). Hard `TimeLimitExceeded` policy is `task_acks_on_timeout=True` → acknowledged/dropped, not dead-lettered (`B6` fixed; runtime path still unprobed — `B10`). | **Verified now** (`full-worker e2e` + replay; `B5`/`B6` resolved `2026-12-24T01:35Z`) |
| 7 | `STARTED`, `PROGRESS`, `SUCCESS`, `FAILURE` observable via `AsyncResult` / `client.status` | `config.py:136-137`, `client.py:186-225`, `tasks/system.py:43-86` | `tests/test_results.py` (3 `unit` + 2 `integration`; 2 integration passed in isolation) + `test_e2e.py::{test_started_state,test_progress,test_failure_logged}` (passed) | Full Redis round-trip & live worker state transitions verified; the 3 pure-logic tests now carry `@pytest.mark.unit` and run offline (`B7` resolved `2026-12-24T01:21Z`). | **Verified now** (`unit`/`integration`/`full-worker e2e`) |
| 8 | Chord callback receives all group results | `tasks/workflows.py:16-53`, `config.py:103` | `tests/test_e2e.py::test_chord` (passed) | Full worker fan-out (3 `add` tasks) → Redis barrier → `summarize` callback (`{"sum": 12, "count": 3}`). Volatile across Redis restart. | **Verified now** (`full-worker e2e`) |
| 9 | Beat fires periodic task ≥2 times within test window | `config.py:197-227`, `tasks/periodic.py:47-65`, `scripts/start_beat.sh` | `tests/test_e2e.py::test_beat_fires` (`-m slow`, passed) | Proves a test-spawned Beat (`CELERY_BEAT_TEST=1`, 2s interval) publishes `heartbeat` ≥2 times to live workers and increments Redis counter. Does not test `scripts/start_beat.sh` PID guard or 30s/cron schedules. | **Verified now** (`full-worker e2e`, `slow`) |
| 10 | Re-delivered tasks do not duplicate side effects (idempotency key honoured) | `core/idempotency.py:40-55`, `tasks/periodic.py:63,104,122` | `tests/test_idempotency.py` (3 unit passed + neg. control `nx=False` → failed); `test_tasks.py::test_periodic_task_is_idempotent` (passed offline after `B1` fix) | `test_idempotency.py` proves `once()` against `_FakeRedis`; `test_periodic_task_is_idempotent` now passes offline with injected `_redis()` (`B1` resolved `2026-12-24T01:21Z`). **No live-broker redelivery e2e test exists**. Bounded by Redis volatility and TTL. | **Verified now** (`unit` offline); live redelivery e2e still absent |
| 11 | Payload encryption round-trips; tampered tokens & disallowed URLs rejected | `security.py:43-89`, `tasks/io.py:39-68,135-177` | `tests/test_security.py` (8 unit passed) | Eager/offline unit proof of Fernet AES-128-CBC+HMAC-SHA256 round-trip, tamper rejection, missing-key refusal, and `validate_url` SSRF guard. No live-broker e2e test of `decrypt_and_process`. | **Verified now** (`unit`) |
| 12 | Dedicated vhost/user work without touching chapters 1–8 defaults | `scripts/setup_rabbitmq.sh`, `config.py:26-53` | `setup_rabbitmq.sh` + Management API `/api/permissions` + `verify_setup.sh` on both `/` and `celery_vhost` (both exit `0`) | Confirmed `guest` retains `/` and `celery_user` has `.*` scoped strictly to `celery_vhost`, with full `ping`→`pong` round-trip. Note: `celery-dlx-fallback` policy `.*` also matches `dead_letter`. | **Verified now** (`full-worker e2e` + Management API oracle) |
| 13 | Consumed work lanes drain to 0; `dead_letter` holds only intentional failures | `tests/test_e2e.py:518-595`, `tests/helpers.py:152-185` | `test_queues_empty_after_full_run` + `test_dead_letter_only_holds_intentional_failures` (both passed) | Proves each *consumed* lane drains after 1 probe task and `dead_letter` receives exactly 1 `always_fails` message after an explicit `purge_queues(("dead_letter",))`. Does not verify unconsumed lanes in `fast` tier. Queue stats now report only `messages`/`consumers` (AMQP 0-9-1 passive declare has no unacked count — `B4` fixed `2026-12-24T01:35Z`). | **Verified now** (`full-worker e2e`) |
| 14 | `README.md` maps every section 5.1–5.10 to file, command, and test | `9-Celery-with-RabbitMQ/README.md:179-193` | Static inspection (`2026-12-24`) | Map exists for 5.1–5.10 (note minor editorial glitch in `README.md:91-92,270` and mislabelling of E16/E17 as chapter errata; `README.md` left untouched per review boundary). | **Verified now** (`static`) |
| 15 | Every phase has a red transcript showing tests failing before implementation | Historical TDD record (pruned) | Transcript audit (§6.2) | The historical audit recorded 11 transcript files (since pruned), **but** Phase 4 (`NameError`), Phase 5 (`PreconditionFailed`), Phase 7 (missing `test_soft_time_limit`), Phase 8 (`test_beat_fires` red only in the green transcript), and Phase 10 (`PreconditionFailed` + 1 immediate pass) deviated from strict §6.0 rules. | **Contradicted in part** (historical, §6.2) |
| 16 | No test is skipped/xfailed, and no test passes without a recorded red | `tests/` | `pytest -q -rsx` (offline skips 21 tests when stack down; isolated e2e/integration had 0 skips) | Zero `xfail` markers; with stack running, 0 skipped. Offline `pytest -q -rsx -o addopts=""` now exits `0` (`68 passed, 21 skipped`; `B1` fixed and `B7` skip guard now checks `not redis_ok`, `2026-12-24T01:21Z`). Recorded-red rule violated for items in #15. | **Partially contradicted** (§6.2 only; `B1` resolved) |
| 17 | Every GREEN bullet traces to a test | §5.2, §6.1, §9 | Static cross-reference (`2026-12-24`) | Several originally planned GREEN items were omitted (`task_annotations`, Compose profiles, `broker_heartbeat` — `B9`); some implemented scripts (`start_flower.sh`, `start_beat.sh` PID guard, `gen_certs.sh`) have no automated pytest coverage. | **Contradicted in part** (`B9`, `B10`) |

---

## 8. Test Strategy, Marker Inventory, and Falsification Summary

### Actual Marker Breakdown (`89` tests total, re-verified `2026-12-24T01:22Z` via `pytest -o addopts="" --collect-only -q`)

| Tier | Pytest Selection | Count | Requires Broker / Redis / Worker? | Verified Behavior (`2026-12-24`, post-`B1`/`B7` fix) |
|---|---|---|---|---|
| **Unit** | `-m unit` | `68` | None (`task_always_eager=True`) | **68 passed, 0 failed** offline with RabbitMQ & Redis closed (`B1` fixed: `periodic.heartbeat` passes injected `_redis()` to `record_execution`; 3 pure-logic tests in `test_results.py` now marked `unit` — `B7`). Also **68 passed** with `CELERY_RESULT_BACKEND=redis://localhost:26379/0`. |
| **Unmarked pure logic** | *(none — deselected by `-m unit`)* | `0` | None | **0 remaining** — the prior 3 unmarked tests (`tests/test_results.py:51,86,100`) now carry `@pytest.mark.unit` (`B7` resolved). |
| **Integration** | `-m integration` | `2` | Redis (`tests/test_results.py:119,130`) | **2 skipped** offline with RabbitMQ & Redis closed; skip guard now checks `not redis_ok` (`conftest.py:49`, `B7`), so Redis integration tests skip whenever Redis is down even if RabbitMQ is up. Previously verified `2 passed` against isolated Redis `7.4.11`. |
| **E2E (non-slow)** | `-m "e2e and not slow"` | `17` | RabbitMQ + Redis + workers | **17 passed** against isolated RabbitMQ `4.4.0` + Redis `7.4.11` + 4 lanes (audit evidence; skipped offline when RabbitMQ closed). |
| **Slow E2E** | `-m slow` | `2` | RabbitMQ + Redis + workers (+ Beat) | **2 passed** (`test_soft_time_limit`, `test_beat_fires`); excluded from default `pytest` by `pyproject.toml:31` (`addopts = "-m 'not slow'"`). |

Fresh full-offline check (`2026-12-24T01:22Z`, RabbitMQ & Redis closed): `python -m pytest -q -rsx -o addopts=""` → exit `0`, `68 passed, 21 skipped in 0.15s` (21 skips = 2 integration + 17 e2e + 2 e2e+slow). Unit collection: `python -m pytest -m unit --collect-only -q` → `68/89 tests collected (21 deselected)`. Both exact unit gates requested for `B1`/`B7` returned `68 passed, 21 deselected in 0.17s` (exit `0`). Post-`B3`–`B6` checks on `2026-12-24`: offline `python -m pytest -q -m unit` → exit `0`, `68 passed, 21 deselected in 0.23s` (`01:33:54Z`); full e2e + slow `python -m pytest -m "e2e or slow" -q -rsx` against isolated RabbitMQ `4.4.0` + Redis `7.4.11` + 4 lanes → exit `0`, `19 passed, 70 deselected in 20.53s` (`01:34:58Z`–`01:35:19Z`).

### Negative Controls Executed (`2026-12-24`, Disposable Copy Outside Repo)

To confirm key tests are real oracles rather than tautologies, three targeted mutations were run in a disposable temp copy (original checkout untouched):
1. **DLQ negative control:** Changed `task_acks_on_failure = False` → `True` in `config.py`, restarted `default` worker, ran `test_e2e.py::test_dead_letter` → **FAILED** (`exit 1`: `AssertionError: always_fails was acked instead of dead-lettered (no DLX/nack); assert 0 > 0`).
2. **Priority negative control:** Removed `{"x-max-priority": 10}` from `test_priority_order`'s probe queue → **FAILED** (`exit 1`: observed FIFO `['bulk-1', 'bulk-2', 'bulk-3', 'critical-1', 'critical-2']`).
3. **Idempotency negative control:** Changed `nx=True` → `nx=False` in `core/idempotency.py:55`, ran `test_idempotency.py::test_second_execution_is_noop` → **FAILED** (`exit 1`: `assert True is False`).
4. **Mutual TLS negative controls:** Against RabbitMQ `4.4.0` configured with `deploy/rabbitmq.conf.example`, connecting without a client cert failed with `SSLError: TLSV13_ALERT_CERTIFICATE_REQUIRED`, and connecting with an untrusted CA failed with `SSLCertVerificationError: CERTIFICATE_VERIFY_FAILED`.

---

## 9. Chapter 5 Coverage Matrix (PDF-Verified Citations)

Page numbers refer to Walter Oliveira, *Python with RabbitMQ* (2025), Chapter 5 (**PDF pp. 400–519**).

### 5.1 — Introduction and Integration (PDF pp. 402–408)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Celery/worker/broker/result architecture (pp. 402–404) | `README.md`, `PLANS.md` §3 | Static review — **Verified** |
| Install Celery & RabbitMQ client (p. 404; see E15) | `pyproject.toml`, `requirements.txt` | Pinned deps verified via `importlib.metadata` — **Verified** |
| Running RabbitMQ (pp. 404–405) | `docker-compose.yml` | `docker compose config` + isolated `4.4.0` — **Verified** |
| App creation, `@app.task`, worker, `.delay()`/`send_task` (pp. 405–406) | `app.py`, `tasks/{math,system}.py`, `client.py`, `scripts/{start_worker.sh,run_task.py}` | `test_tasks.py`, `test_client.py`, `test_e2e.py::{test_add_e2e,test_echo}`, `verify_setup.sh` — **Verified** |
| Scenarios: email, image/IO, data jobs, periodic (pp. 406–408) | `tasks/{io,data,periodic}.py` | `test_tasks.py` (unit; `test_periodic_task_is_idempotent` passes offline after `B1` fix, `2026-12-24T01:21Z`) |

### 5.2 — Installing, Configuring, Production Defaults (PDF pp. 409–421)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Version pinning & Python compatibility (pp. 409–411; see E13) | `pyproject.toml` (`>=3.13`, `celery==5.7.0`), `requirements.txt` | Verified via `importlib.metadata` — **Verified** |
| Broker URL (`pyamqp://`) & setup verification (pp. 412–414) | `config.py::build_broker_url`, `.env.example`, `scripts/verify_setup.sh` | `test_config.py`, `verify_setup.sh` (exit `0` isolated) — **Verified** |
| Result backend (Redis default; SQLite documented) (pp. 414–415) | `config.py:23,103`, `README.md:173-175` | `test_results.py` (3 `unit` + 2 `integration` passed in isolation) — **Verified** (`B7` fixed `2026-12-24T01:21Z`) |
| Production security (TLS, users) (pp. 415–416) | `deploy/rabbitmq.conf.example`, `scripts/{gen_certs,setup_rabbitmq}.sh`, `config.py::build_broker_use_ssl` | mTLS positive/negative probes + `setup_rabbitmq.sh` — **Verified** (no Compose TLS profile — `B9`) |
| Production limits (concurrency, TTL, time limits; **rate limits omitted**) (pp. 416–417) | `config.py:131-132`, `tasks/system.py:45-46`, `run_task.py --expires`, worker `-c` | `test_countdown_expiry` (worker-side revoke path), `test_soft_time_limit`; **`task_annotations` rate limits NOT implemented (`B9`)** |
| Production performance & monitoring (pp. 418–421) | `routing.py::LANES`, durable queues, `scripts/{start_flower.sh,check_queues.py}` | `test_burst_all_succeed_once`, `test_queue_depth` (Flower UI **unverified** — `B10`) |

### 5.3 — Task Design, Structure, Maintainability (PDF pp. 422–432)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| `@app.task`, domain modules, centralized env config (pp. 422–427) | `src/celery_app/{app,config}.py`, `tasks/*` | `test_tasks.py`, `test_config.py`, `test_routing.py` — **Verified** |
| Pure helper functions & separation of concerns (pp. 425–428) | `core/{validation,retry,timing,idempotency,counters}.py`, `client.py`, `tasks/data.py` | `test_tasks.py::test_transform_is_pure`, `test_client.py` — **Verified** |
| Idempotent tasks (p. 428) | `core/idempotency.py::once`, `tasks/periodic.py` | `test_idempotency.py` (`unit` + neg. control) + `test_periodic_task_is_idempotent` passing offline (`B1` fixed `2026-12-24T01:21Z`); **no e2e redelivery test** |
| Testability & mocking (p. 429) | `tests/conftest.py` (`eager_app`), fakes in unit tests | **68/68** `unit` pass offline (`B1`/`B7` fixed `2026-12-24T01:21Z`) |
| Task pipelines / chaining (pp. 429–431) | `tasks/data.py::{build_pipeline,run_pipeline}` | `tests/test_tasks.py::test_pipeline_orders_steps` (**unit only** — earlier §9 mistakenly cited a non-existent `test_e2e.py::test_pipeline_orders_steps`) |

### 5.4 — Running Workers and Monitoring (PDF pp. 433–449)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Passive queue monitoring (`passive=True`) (pp. 435–436; E9) | `scripts/check_queues.py` | `test_queues.py` (3 unit) + `test_e2e.py::test_queue_depth` — **Verified for `messages`/`consumers`; misleading `unacked` column removed (`B4` fixed `2026-12-24T01:35Z`; AMQP 0-9-1 `Queue.DeclareOk` has no unacked count)** |
| Execution timing (pp. 435–437) | `core/timing.py::timed` (used in `io.process_image`), `logging.py::on_task_postrun` | `test_timing.py` (3 unit) — **Verified** |
| Progress tracking (`PROGRESS` state) (pp. 438–440) | `tasks/system.py::progress_task`, `client.wait_progress` | `test_tasks.py::test_progress_task_updates_meta`, `test_e2e.py::test_progress` — **Verified** |
| Error handling, ack/nack, structured logs (pp. 441–448; E10) | `logging.py` (`task_prerun/postrun/failure/retry`, `worker_task_log_format`), Phase 5 DLX | `test_config.py::test_logging_registers_task_signals`, `test_e2e.py::{test_failure_logged,test_dead_letter}` — **Verified** (`B3` fixed `2026-12-24T01:35Z`: `worker_task_log_format` asserted and read by Celery `Logging`) |
| Parallelization & connection pooling (pp. 444–447) | `start_workers.sh`, prefork pool; Celery default `broker_pool_limit=10` | `test_burst_all_succeed_once`; **`broker_pool_limit` not explicitly configured (`B9`)** |
| Management UI, `inspect`, Flower (pp. 448–449) | `scripts/start_flower.sh`, `verify_setup.sh` (`inspect ping/stats`) | `inspect ping/stats` verified; **Flower UI not runtime-tested (`B10`)** |

### 5.5 — Priority Queues (PDF pp. 450–459)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Priority queue topology & `x-max-priority` (pp. 450–454; E1, E2, E8, E11) | `routing.py` (`CELERY_QUEUES`, `CELERY_ROUTES`, `MAX_PRIORITY=10`) | `test_routing.py` (9 unit) + Management API oracle — **Verified** |
| Per-message `priority=` & ordering within queue (pp. 451–454) | `client.submit(priority=...)`, `run_task.py --priority`, `tasks/priority.py`, `scripts/demo_priority.py` | `test_e2e.py::test_priority_order` (probe queue + neg. control) + `demo_priority.py` (single-consumer worker, exit `0`) — **Verified** |
| Dedicated workers per lane & recycling (pp. 455–459) | `routing.py::LANES`, `start_workers.sh`, `MAX_TASKS_PER_CHILD=100` (CLI) | `test_config.py::test_lanes_cover_every_work_queue`, `inspect stats` (`max-tasks-per-child: 100`) — **Verified** |

### 5.6 — Retries and Failure Handling (PDF pp. 460–474)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| `bind=True`, `max_retries`, `self.retry`, backoff + jitter (pp. 460–464) | `core/retry.py::backoff`, `tasks/system.py::fail_then_succeed` | `test_retries.py` (4 unit) + `test_e2e.py::test_retry_then_success` — **Verified** |
| Dead-lettering on terminal failure & replay (pp. 465–474; E10) | `config.py:117,129-130`, `routing.py:71-80,121-127`, `topology.py`, `tasks/system.py::always_fails`, `scripts/replay_dead_letter.py` | `test_e2e.py::test_dead_letter` (+ neg. control) & `test_dead_letter_replay` (**real worker-rejected Celery v2 message replayed to `x-first-death-queue` with properties preserved, publisher confirms, `retries` bumped**; `B5` & `B6` fixed `2026-12-24T01:35Z`; targeted replay test `1 passed in 0.51s`) |
| TTL / stale message expiry (pp. 465–469) | `tasks/system.py::stale_task`, `expires=` | `test_e2e.py::test_countdown_expiry` (worker-side `REVOKED`) + separate live probe for broker-side expiry → DLX — **Verified with dual-path distinction** |

### 5.7 — Storing and Retrieving Results (PDF pp. 475–488)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Result backend & TTL (pp. 475–480; E7, E12) | `config.py` (`result_backend`, `result_expires=3600`, `result_extended=True`, `task_track_started=True`) | `test_results.py` (integration) + `redis-cli TTL` = `3600` — **Verified** |
| Status normalisation, polling, revoke, forget (pp. 480–486) | `client.py::{status,wait,revoke,forget}`, `run_task.py --status/--revoke/--forget`, `tests/helpers.py::wait_for_result` | `test_results.py`, `test_helpers.py`, `test_e2e.py::test_started_state` — **Verified** |
| Group/chord fan-in (pp. 475–488) | `tasks/workflows.py` | `test_e2e.py::test_chord` — **Verified** |
| Optional HTTP/Flask adapter (pp. 484–486) | *Not implemented (explicitly optional / non-goal)* | Deliberately omitted |

### 5.8 — Distributing Tasks Across Multiple Servers (PDF pp. 489–495)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Routing to `io`/`cpu` lanes, multi-worker concurrency & `-n` (pp. 489–492) | `routing.py::{CELERY_ROUTES,LANES}`, `lanes.py`, `start_workers.sh`, `deploy/Dockerfile` | `test_config.py::test_lanes_cover_every_work_queue`, `test_e2e.py::test_burst_all_succeed_once` (20 tasks) — **Verified** (single-host only; no Compose `worker` profile — `B9`) |
| Prefetch tuning per lane (pp. 492–493) | `routing.py:178-185`, `start_workers.sh:58` | `test_config.py::test_prefetch_multiplier_per_lane` — **Verified** |
| Soft/hard time limits (pp. 491–492) | `config.py:135-137`, `tasks/system.py:45-46` | `test_e2e.py::test_soft_time_limit` (`-m slow`, soft `2s` only). Hard `5s` `time_limit` policy is `task_acks_on_timeout=True` → acknowledged/dropped (not requeued, not dead-lettered; `B6` fixed; runtime hard-timeout path still unprobed — `B10`) |

### 5.9 — Using Beat for Task Scheduling (PDF pp. 496–508)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Beat installation & setup (pp. 496–501; E4, E5) | Ships with `celery==5.7.0`; `scripts/start_beat.sh` (`--schedule=logs/celerybeat-schedule`, PID guard) | `start_beat.sh` `bash -n` OK; PID guard not unit-tested (`B10`) |
| Interval & `crontab` schedules (`solar` optional) (pp. 498–502) | `config.py::BEAT_SCHEDULE` (`heartbeat`, `cleanup`, `daily-report`, `test-tick`) | `test_config.py::{test_beat_entries_reference_registered_tasks,test_beat_timezone_is_utc}` — **Verified** |
| Time limits & failure/retry handling in periodic tasks (pp. 503–507; E3) | `tasks/periodic.py::{heartbeat,cleanup,daily_report}` | `test_e2e.py::{test_periodic_retry,test_beat_fires}` + `test_periodic_task_is_idempotent` offline (`B1` fixed `2026-12-24T01:21Z`) — **Verified** |

### 5.10 — Security and Best Practices (PDF pp. 509–519)

| Book Topic | As-Built Artifact | Actual Verification & Status (`2026-12-24`) |
|---|---|---|
| Dedicated vhosts, users, permissions (pp. 509–511, 518) | `scripts/setup_rabbitmq.sh`, `config.py::build_broker_url` | `test_config.py::test_no_guest_credentials_when_user_set`, Management API `/api/permissions`, `verify_setup.sh` on `celery_vhost` — **Verified** |
| TLS/SSL transport (`amqps`, 5671) (pp. 510–511) | `deploy/rabbitmq.conf.example`, `scripts/gen_certs.sh`, `config.py::build_broker_use_ssl`, `src/celery_app/pika_connection.py` | `test_config.py::test_tls_env_switches_to_amqps` + live mTLS positive/negative probes + pika env-resolution checks — **Verified** (no Compose TLS profile — `B9`; `B8` scripts/helpers now honour `CELERY_TLS`/`CELERY_BROKER_URL`) |
| DoS resistance: bounded queues (**rate limits omitted**) (pp. 512–513) | `routing.py:114-118` (`io`: `x-max-length=10000`, `x-overflow=reject-publish`), `config.py:131-132,149` | `test_routing.py::test_io_queue_is_bounded` + live overflow `MessageNacked` probe — **Verified** (`task_annotations` omitted — `B9`) |
| Input validation, JSON-only, Fernet payload encryption (pp. 513–517) | `security.py`, `core/validation.py`, `tasks/io.py::{fetch_url,send_email,decrypt_and_process}`, `config.py:107-109` | `test_security.py` (8 unit), `test_tasks.py` — **Verified** (`x-payload-key` header omitted — `B9`) |
| Security logging / audit trail (pp. 514, 517–518; E6, E14) | `logging.py`, `deploy/rabbitmq.conf.example:33-38` | Structured worker logs verified (`test_failure_logged`); `worker_task_log_format` verified (`B3` fixed `2026-12-24T01:35Z`); `rabbitmq_event_exchange` documented only |

---

## 10. Sequencing and Milestones (Completed Historical Record)

| Milestone | Phases | Historical Completion (`2026-11-26`) | Audit Status (`2026-12-24`) |
|---|---|---|---|
| **M0 — Walking skeleton** | 0, 1, 2 | Implemented & green | Verified in isolation; `B7` (`test_result_backend_is_redis` hardcoded-port) fixed & verified `2026-12-24T01:21Z`. |
| **M1 — Resilient worker** | 3, 4, 5 | Implemented & green | Verified in isolation + negative controls; defects `B3` (`worker_task_log_format`), `B4` (unacked column), `B5` (`replay_dead_letter`), `B6` (hard-timeout policy & `confirm_publish` comment) all fixed & re-verified `2026-12-24T01:35Z`. |
| **M2 — Operable system** | 6, 7, 8 | Implemented & green | E2E/integration verified in isolation; **offline unit gate now green** (`68/68`, `B1` fixed; `B7` fixed `2026-12-24T01:21Z`). |
| **M3 — Production-shaped** | 9, 10 | Implemented & green locally | Security/vhost/mTLS verified in isolation; CI workflow fixed & verified in CI mode locally (`B2` resolved); Compose profiles & rate limits unimplemented (`B9`, explicitly deferred). |

---

## 11. Risks, Failure Boundaries, and Mitigations (As-Built)

| # | Risk | As-Built Mitigation & Remaining Exposure (`2026-12-24`) |
|---|---|---|
| R1 | Existing `rabbitmq` container from chapters 1–8 | `docker-compose.yml` preserves `rabbitmq` + `guest@localhost/`; `setup_rabbitmq.sh` adds `celery_vhost` at runtime. |
| R2 | Queue argument mismatch (`PRECONDITION_FAILED`) | Single source of truth in `routing.py`; `test_dead_letter_replay` declares no queues and inherits `QUEUE_TYPE` (`B8`). Pika scripts/helpers now honour `CELERY_TLS`/`CELERY_BROKER_URL` (`B8`). **Exposure:** full e2e under `QUEUE_TYPE=quorum` remains untested and RabbitMQ `4.4.0` rejects `x-max-priority` on quorum queues (`B10`). |
| R3 | `rpc://` → Redis backend migration | Completed; Redis runs volatile (`--save "" --appendonly no`), so results, chords, and `celery_once:*` keys vanish on Redis restart. |
| R4 | Flaky priority tests | `test_priority_order` uses an isolated probe queue (`basic_get`); `demo_priority.py` refuses to run with >0 consumers (`--force` to override). |
| R5 | Failure/timeout ack & DLQ semantics | `task_acks_on_failure=False` + DLX verified with negative control for normal failures. `task_acks_on_timeout=True` now acknowledges hard `TimeLimitExceeded` (dropped; not requeued, not dead-lettered), eliminating the requeue loop (`B6` fixed `2026-12-24T01:35Z`); runtime hard-timeout path still unprobed (`B10`). |
| R6 | Quorum queue + priority compatibility | `QUEUE_TYPE=classic` default; `quorum` opt-in is **untested end-to-end (`B10`)**. |
| R7 | Startup readiness races | `scripts/_common.sh` probes AMQP (`pika` handshake), Redis `PING`, and `celery inspect ping` over configured addresses; local `docker exec` admin calls use `-u rabbitmq` (`setup_rabbitmq.sh`), eliminating the root-owned `.erlang.cookie` race (`B2` fixed `2026-12-24`). `run_e2e.sh` still uses `sleep 2` after starting Beat. |
| R8 | Missing Redis/RabbitMQ in offline runs | `tests/conftest.py` skips `e2e`/`integration` when the stack is down; `B1` (unit test leaked to Redis) and `B7` (`conftest.py:49` now checks `not redis_ok`) fixed & verified `2026-12-24T01:21Z` — offline `-m unit` is `68/68`, full offline run is `68 passed, 21 skipped`. |
| R9 | Duplicate Beat instances | `scripts/start_beat.sh` has a PID-file guard; **caveat:** `run_e2e.sh --tier full` runs Beat while `test_beat_fires` spawns a second Beat subprocess simultaneously. |
| R10 | Worker memory growth | `MAX_TASKS_PER_CHILD=100` passed as CLI flag by `start_worker.sh`/`start_workers.sh`/`Dockerfile` (not set in `config.py`). |
| R11 | Dependency drift | `pyproject.toml`, `requirements.txt`, and `../.venv` are aligned (`celery==5.7.0`, `pytest==9.2.0`, `pytest-timeout==2.4.0`). |
| R12 | TLS vs plaintext confusion | `CELERY_TLS=0` default keeps `5672` open; `verify_setup.sh`/`check_queues.py`/`replay_dead_letter.py`/`tests/helpers.py` now honour `CELERY_TLS`/`CELERY_BROKER_URL` via `pika_connection.py` (`B8` fixed `2026-12-24`). **Exposure:** no Compose TLS profile exists (`B9`). |
| R13 | Windows shell compatibility | Bash scripts require WSL/Git-Bash (unchanged). |
| R14 | CI clean-room failure | `.github/workflows/celery-e2e.yml` sets `CI=true`/`SKIP_COMPOSE=1`; `run_e2e.sh` skips Compose and `_common.sh` uses protocol-level readiness probes, so service container names/ports no longer collide (`B2` fixed `2026-12-24`). Live GitHub Actions run still unverified (`B10`). |
| R15 | Unverified dead-letter replay fidelity | `scripts/replay_dead_letter.py` now reads `x-first-death-queue` (fallback `x-death[0]['queue']`), preserves `content_encoding`/`correlation_id`/`priority`, and calls `confirm_delivery()` before publish/`basic_ack`; verified by e2e replaying a real Celery v2 dead letter (`B5` fixed `2026-12-24T01:35Z`). |

---

## 12. Errata: Original PDF (E1–E15) vs. Original Plan Corrections (P1–P4)

### 12.1 Chapter 5 Book Errata (Verified Against Original Oliveira 2025 PDF)

| # | Book Claim & Verified PDF Page | Technical Correction (`celery==5.7.0` / RabbitMQ `4.4.0`) |
|---|---|---|
| E1 | "The lower the priority value, the higher the priority"; `priority 0` > `priority 10`; negative numbers allowed (§5.5, **PDF pp. 451–453**) | That is Redis's convention. On **RabbitMQ, higher unsigned integers `0–255` are higher priority** (`priority=9` dequeued before `priority=1`), bounded by the queue's `x-max-priority` (`10` here). Ignored without `x-max-priority`. |
| E2 | Workers "will process tasks from the `high_priority` queue first" / "from the highest priority queue first" (§5.5, **PDF pp. 451–452**) | Not guaranteed across queues on a single worker. Isolate lanes with **separate workers** (`-Q`) and order *within* a queue via message `priority`. |
| E3 | `@app.task(soft_time_limit=300, hard_time_limit=360)` (§5.9, **PDF p. 503**) | No `hard_time_limit` task option exists in Celery. Use `soft_time_limit=..., time_limit=...`. |
| E4 | `pip install celery[redis] celery-beat` / `celery[beat]` (§5.9, **PDF pp. 497, 501**) | Neither `celery-beat` nor the `celery[beat]` extra exists; Beat ships inside `celery`. |
| E5 | Beat "stores the schedule in a persistent database, such as Redis or the Django ORM" (§5.9, **PDF pp. 501, 508**) | Default `PersistentScheduler` (`celery/beat.py:583-584`) stores last-run times in a local Python `shelve` file (`celerybeat-schedule`). A DB schedule requires `django-celery-beat`. |
| E6 | `app.conf.CELERYD_LOG_LEVEL = 'DEBUG'` (§5.10, **PDF p. 517**) | Removed pre-4.0 name. **Note:** `worker_log_level` also **does not exist** in `celery==5.7.0` (`celery.app.defaults`) — pass `--loglevel=DEBUG` on the worker CLI (or configure Python `logging`). |
| E7 | `from celeryconfig import app` (§5.7, **PDF p. 478**) | Config modules hold settings only; the app lives in `celery_app/app.py`. |
| E8 | `app.conf.task_queues = {'high_priority': {...}}` dict-of-dicts (§5.5, **PDF p. 454**) | `kombu.Queue(name, Exchange(...), routing_key=..., queue_arguments=...)` is unambiguous and type-checked. |
| E9 | Unguarded `channel.queue_declare(..., passive=True)` (§5.4, **PDF p. 435**) | Raises `ChannelClosedByBroker` (`404 NOT_FOUND`) and closes the channel on missing queues; open a fresh channel per queue. |
| E10 | `basic_nack(..., requeue=True)` on failing messages (§5.4 **PDF p. 448**; §5.6 **pp. 460–474**) | Immediate requeue creates a hot retry loop; use delayed retries (`self.retry(countdown=...)` or DLX + TTL). |
| E11 | `'exchange': 'default'` in `task_queues` (§5.5, **PDF p. 454**) | RabbitMQ's *default* exchange is the nameless `""` exchange; a named `default` exchange is an ordinary direct exchange. |
| E12 | `print("Task result:", result.result)` immediately after `add.delay(4, 6)` (§5.7, **PDF p. 479**) | Returns `None` while `PENDING`; poll `.ready()` or call `.get(timeout=...)`. |
| E13 | "Celery 5.x, for example, supports Python 3.7 and above" (§5.2, **PDF p. 410**) | Dated for Celery `5.7.0`; this project pins Python `>=3.13` (`3.13.14` verified) and `celery==5.7.0`. |
| E14 | "RabbitMQ supports audit logging" via `log.level`/`log.file` in `rabbitmq.conf` (§5.10, **PDF pp. 514, 517–518**) | Standard broker logs are not a full audit-log plugin; combine broker logs (`log.console.level`), `rabbitmq_event_exchange`, and structured worker logs. |
| E15 | `pip install pika  # For RabbitMQ integration` (§5.1 **PDF p. 404**; §5.8 **p. 489**) | Celery's `pyamqp://` transport uses Kombu's `amqp` (`amqp==5.4.2`), not `pika`. Here `pika==1.4.4` is used only by standalone scripts (`check_queues.py`, `replay_dead_letter.py`, `demo_priority.py`, `tests/`). |

### 12.2 Original-Plan Corrections (Not from the PDF; Surfaced During Implementation & Audit)

| # | Earlier Plan Claim | Verified Correction (`2026-12-24`) |
|---|---|---|
| P1 | `x-overflow: reject-publish-dlq` on classic `io` queue *(mislabelled E16 in `README.md`)* | Quorum-queue only; RabbitMQ `4.4.0` rejects it on classic queues (`406 invalid_overflow`). Code uses `reject-publish`. |
| P2 | `task_acks_on_failure_or_timeout = False` *(mislabelled E17 in `README.md`)* | Deprecated for 6.0 in `celery==5.7.0` (`celery/app/task.py:347-349`); split into `task_acks_on_failure` + `task_acks_on_timeout`. `task_acks_on_timeout=False` would **requeue** hard timeouts, so `B6` set it to `True` (acknowledge/drop; verified `2026-12-24T01:35Z`). |
| P3 | `task_queue_max_priority = 10` global setting | Injects `x-max-priority` on every queue (`celery/app/amqp.py:130-133`), conflicting with `default`. Omitted; declared per queue in `routing.py`. |
| P4 | Earlier prose on `expires=`, `result_expires`, `confirm_publish`, direct-exchange routing, and `worker_log_level` | Corrected in §3 and §12.1 against `celery==5.7.0`, `kombu==5.7.0`, `amqp==5.4.2`, and live RabbitMQ `4.4.0` / Redis `7.4.11` probes. |

---

## 13. Current Blockers, Verified Defects, and Unverified Claims

Defects recorded during the `2026-12-24` audit. **`B1` and `B7` were fixed and re-verified in the `2026-12-24T01:21Z`–`01:22Z` follow-up; `B3`–`B6` were fixed and re-verified in the `2026-12-24T01:33Z`–`01:35Z` follow-up; `B2` and `B8` were fixed and re-verified in the `2026-12-24T01:40Z`–`01:46Z` follow-up (all marked RESOLVED). `B9` remains explicitly deferred/out of scope and `B10` remains unverified boundaries.** Each row records its exact reproduction and resolution.

| ID | Severity | Location | Exact Reproduction & Observed Output (`2026-12-24`) | Minimal Follow-Up / Resolution |
|---|---|---|---|---|
| **B1** — **RESOLVED** (`2026-12-24T01:21Z`) | **Blocker** | `src/celery_app/tasks/periodic.py:61`, `tests/test_tasks.py:146-180` | Pre-fix, with Redis stopped: `python -m pytest -q -m unit` → `exit 1` (`64 passed, 1 failed, 24 deselected`). `test_periodic_task_is_idempotent` failed with `redis.exceptions.ConnectionError: Error 61 connecting to localhost:6379` because `periodic.py:61` called `record_execution(HEARTBEAT_COUNTER_ID)` (live Redis via `counters.py:35`) before line 63 used monkeypatched `periodic._redis()`. | **Applied & verified (`2026-12-24T01:21Z`–`01:22Z`):** `periodic.py:61` now calls `record_execution(HEARTBEAT_COUNTER_ID, client=_redis())`. Fresh gates with RabbitMQ (`5672`) & Redis (`6379`/`26379`) stopped: `python -m pytest -q -m unit` → exit `0`, `68 passed, 21 deselected`; `CELERY_RESULT_BACKEND=redis://localhost:26379/0 python -m pytest -q -m unit` → exit `0`, `68 passed, 21 deselected`; `python -m pytest -q -rsx -o addopts=""` → exit `0`, `68 passed, 21 skipped`. |
| **B2** — **RESOLVED** (`2026-12-24T01:40Z`–`01:40:24Z`) | **Blocker** | `.github/workflows/celery-e2e.yml:17-59`, `scripts/run_e2e.sh:71-75`, `scripts/_common.sh:8-37` | Static audit: CI defines GitHub Actions `services:` (`rabbitmq`, `redis`) binding host ports `5672`/`15672`/`6379` under runner-generated container names, then executes `./scripts/run_e2e.sh --tier full`, which runs `docker compose up -d` (port collision on `5672`/`15672`/`6379`) and `docker exec rabbitmq ...` / `docker exec celery-redis ...` (container names absent). Additionally, `docker exec "$RABBITMQ_CONTAINER"` runs as `root` without `-u rabbitmq`, which can cause `/var/lib/rabbitmq/.erlang.cookie: eacces` if polled before broker boot finishes (reproduced during audit). | **Applied & verified (`2026-12-24T01:40Z`–`01:40:24Z`):** `_common.sh` now probes AMQP via `pika.BlockingConnection(connection_parameters())` and Redis via `redis.Redis.from_url(...).ping()`; `run_e2e.sh` skips `docker compose up -d` when `CI=true` or `SKIP_COMPOSE=1`; workflow sets `CI`/`SKIP_COMPOSE`; local `docker exec` admin command uses `-u rabbitmq` (`setup_rabbitmq.sh`). Verified with disposable containers on isolated ports (`CI=true ... ./scripts/run_e2e.sh --tier full` → exit `0`, `19 passed, 70 deselected in 21.31s`); `bash -n` 9/9 OK. Live GitHub Actions run remains unverified (`B10`). |
| **B3** — **RESOLVED** (`2026-12-24T01:35Z`) | **Defect** | `src/celery_app/logging.py:189`, `tests/test_config.py:104-105` (now `112-113`) | Source introspection (`celery/app/log.py:59`, `celery.app.defaults`): Celery `5.7.0` reads `worker_task_log_format`, **not** `task_log_format`. `logging.py:189` set an ignored attribute, and `test_config.py:104-105` asserted on the wrong attribute. | **Applied & verified (`2026-12-24T01:35Z`):** renamed both to `worker_task_log_format` (`logging.py:189`; `test_config.py:112-113`). Direct check: `celery.app.log.Logging(app).task_format` equals `logging.TASK_LOG_FORMAT`. Offline `python -m pytest -q -m unit` → exit `0`, `68 passed, 21 deselected` (`01:33:54Z`). |
| **B4** — **RESOLVED** (`2026-12-24T01:35Z`) | **Defect** | `scripts/check_queues.py:80` (pre-fix) | Source (`pika/spec.py:1078-1107`) + live oracle: AMQP 0-9-1 `Queue.DeclareOk` has only `queue`, `message_count`, `consumer_count`. With 1 unacked message in `default`, `rabbitmqctl list_queues` reported `default 0 1` while `collect_queue_stats(("default",))` returned `{'messages': 0, 'unacked': 0, 'consumers': 0}`. | **Applied & verified (`2026-12-24T01:35Z`):** removed the always-zero `unacked` key/column from `scripts/check_queues.py`; `collect_queue_stats` returns `{"messages", "consumers"}` and `test_queues.py::test_queue_depth_reports_consumers` asserts those keys. Live `python scripts/check_queues.py` printed header `queue messages consumers` with rows `default 0 1`, `high_priority 0 1`, `low_priority 0 1`, `io 0 1`, `cpu 0 1`, `dead_letter 0 0`; offline unit (`68 passed`) and full e2e+slow (`19 passed`) gates passed. |
| **B5** — **RESOLVED** (`2026-12-24T01:35Z`) | **Defect** | `scripts/replay_dead_letter.py:78,88-98`, `tests/test_e2e.py:270-315` | Live dead-letter wire inspection: RabbitMQ sets `x-first-death-queue` / `x-death[0]['queue']`, **not** `x-original-queue` (`None`), so replay without `--target-queue` always routed to `default`. `replay()` also stripped `content_encoding`, `correlation_id`, `priority`, and called `basic_ack` without `channel.confirm_delivery()`. `test_dead_letter_replay` used a synthetic non-Celery-v2 JSON body (`{"task": ..., "id": ...}`) on a probe queue rather than replaying a real worker-rejected task. | **Applied & verified (`2026-12-24T01:35Z`):** `replay_dead_letter.py` resolves destination via `_first_death_queue()` (`x-first-death-queue`, fallback `x-death[0]['queue']`, then `default`), preserves `content_encoding`, `correlation_id`, `priority` (plus headers/content_type/delivery_mode), and calls `channel.confirm_delivery()` before publish/`basic_ack`. `test_dead_letter_replay` now drives the real worker with `always_fails`, verifies the genuine Celery v2 dead letter (`x-first-death-queue='default'`, `x-death[0]['queue']='default'`, v2 `[args, kwargs, embed]` body), replays without `target_queue`, waits for re-dead-letter, and asserts properties/body/retries. Targeted test: exit `0`, `1 passed in 0.51s` (`01:35:23Z`–`01:35:24Z`); full e2e+slow suite: exit `0`, `19 passed, 70 deselected in 20.53s` (`01:34:58Z`–`01:35:19Z`). |
| **B6** — **RESOLVED** (`2026-12-24T01:35Z`) | **Defect / Semantic Mismatch** | `src/celery_app/config.py:120-125, 147-149` (now `120-130, 152-158`) | Source (`celery/worker/request.py:610-614, 757-761`): `task_acks_on_timeout = False` executes `self.reject(requeue=True)` on hard `TimeLimitExceeded` (requeueing instead of dead-lettering). Source + live probe: `confirm_publish: True` with default `mandatory=False` (`amqp/channel.py:1696`) acks and silently drops unroutable messages. | **Applied & verified (`2026-12-24T01:35Z`):** set `task_acks_on_timeout = True` (`config.py:130`) so hard `TimeLimitExceeded` is acknowledged/dropped (not requeued, not dead-lettered); rewrote comments for `task_acks_on_failure`/`task_acks_on_timeout` (`config.py:120-130`) and `broker_transport_options` (`config.py:152-158`) to document AMQP `mandatory=False` unroutable-drop semantics and `reject-publish` → `MessageNacked`. Config introspection confirmed `task_acks_on_failure=False`, `task_acks_on_timeout=True`, `confirm_publish=True`; offline unit (`68 passed`) and full e2e+slow (`19 passed`) gates passed. |
| **B7** — **RESOLVED** (`2026-12-24T01:21Z`) | **Test Defects** | `tests/test_results.py:51,86,100`, `tests/test_config.py:18`, `tests/conftest.py:49`, `tests/helpers.py:226-231` | Pre-fix: (1) 3 pure-logic tests in `test_results.py` lacked `@pytest.mark.unit` (deselected by `-m unit`). (2) `test_result_backend_is_redis` failed (`exit 1`) whenever `CELERY_RESULT_BACKEND` was set to a non-default URL (e.g. port `26379`, observed `AssertionError: assert 'redis://localhost:26379/0' == 'redis://localhost:6379/0'`). (3) `conftest.py:49` used `not (redis_ok or broker_ok)`, failing to skip Redis integration tests if only RabbitMQ was running. (4) `tests/helpers.py:226-231` had unreachable dead code after `return False`. | **Applied & verified (`2026-12-24T01:21Z`–`01:22Z`):** added `@pytest.mark.unit` to the 3 pure-logic tests; `test_result_backend_is_redis` clears `CELERY_RESULT_BACKEND` via `monkeypatch` and reloads `config` (restoring in `finally`); `conftest.py:49` now checks `not redis_ok`; removed dead lines `226-231` from `tests/helpers.py`. Fresh gates with RabbitMQ & Redis stopped: offline `-m unit` → `68 passed, 21 deselected` (exit `0`); `CELERY_RESULT_BACKEND=redis://localhost:26379/0 ... -m unit` → `68 passed, 21 deselected` (exit `0`); offline `-rsx -o addopts=""` → `68 passed, 21 skipped` (exit `0`). |
| **B8** — **RESOLVED** (`2026-12-24T01:42Z`–`01:46Z`) | **Script / Test Portability** | `scripts/verify_setup.sh:25`, `scripts/check_queues.py:26-41`, `scripts/replay_dead_letter.py:27-40`, `tests/helpers.py:101-116` | Pika helpers and `verify_setup.sh` TCP check ignore `CELERY_TLS` / `CELERY_BROKER_URL` (defaulting to plaintext port `5672`). (`test_dead_letter_replay` no longer redeclares `dead_letter` without `x-queue-type`; that declaration was removed in the `B5` rewrite, though the full suite under `QUEUE_TYPE=quorum` remains untested — `B10`.) | **Applied & verified (`2026-12-24T01:42Z`–`01:46Z`):** added `src/celery_app/pika_connection.py` (shared URL/TLS resolution: `CELERY_BROKER_URL` override, `amqps`/`CELERY_TLS` port `5671` + mutual-TLS `SSLOptions`, credentials/vhost parsing); wired `check_queues.py`, `replay_dead_letter.py`, `tests/helpers.py` and `verify_setup.sh` to it. `test_dead_letter_replay` declares no queues and inherits `QUEUE_TYPE` from `routing.py`/topology. Verified: `CELERY_BROKER_URL=pyamqp://guest:guest@localhost:25672// ... ./scripts/verify_setup.sh` → `verify_setup: OK`, `check_queues.py` and `replay_dead_letter.py --dry-run --json` connected on `25672`; Python env checks resolved `amqps` to port `5671` with SSL options; isolated unit `68 passed`; full CI-mode e2e `19 passed`. Full `QUEUE_TYPE=quorum` e2e remains blocked by `x-max-priority` rejection on quorum queues (`B10`). |
| **B9** | **Omitted Scope** | `config.py`, `docker-compose.yml`, `tasks/io.py` | Earlier plan listed `task_annotations`, `broker_heartbeat=30`, explicit `broker_pool_limit`, Compose `flower`/`worker`/`TLS` profiles, and `x-payload-key`/`x-tenant` headers; none exist in the checkout. | Either leave explicitly deferred (as now documented in §5.2) or implement in a dedicated follow-up with tests. |
| **B10** | **Unverified Boundaries** | Runtime operational edges | Not runtime-verified during this review: (1) worker child `SIGKILL` / `task_reject_on_worker_lost` redelivery; (2) hard `TimeLimitExceeded` (`5s`) requeue behavior; (3) `QUEUE_TYPE=quorum` full e2e run; (4) Redis restart mid-chord/mid-idempotency; (5) live Flower UI (`start_flower.sh`); (6) `start_beat.sh` PID-file guard; (7) verbatim host `./scripts/run_e2e.sh` against `docker compose` (skipped to avoid touching shared host `rabbitmq` container/volume); (8) live GitHub Actions CI run. | Treat these boundaries as unverified until probed in an isolated run or CI. |

---

## 14. Command Reference, Environment Variables, and Follow-Up Actions

### Command Reference (Run from `9-Celery-with-RabbitMQ/` with `source ../.venv/bin/activate`)

| Task | Command | Notes |
|---|---|---|
| Start broker + backend | `docker compose up -d` | Starts `rabbitmq` (`5672`, `15672`) + volatile `celery-redis` (`6379`) |
| Declare full topology | `python -m celery_app.topology` | Idempotent; required for `dead_letter` binding |
| Start one worker | `./scripts/start_worker.sh` | Consumes all 5 work lanes (never `dead_letter`); appends to `logs/worker.log` |
| Start all 4 lanes | `./scripts/start_workers.sh` | Reads `python -m celery_app.lanes`; logs to `logs/lanes-*.log` + `logs/worker.log` |
| Start Beat | `./scripts/start_beat.sh` | Single-instance PID guard; `logs/celerybeat-schedule` (`shelve`) |
| Start Flower | `./scripts/start_flower.sh` | `http://localhost:5555`, DB at `logs/flower.db` |
| Verify setup | `./scripts/verify_setup.sh` | Works on `/` or `celery_vhost`; honours `CELERY_TLS` (`amqps` on `5671` with cert env) and `CELERY_BROKER_URL` (`B8` fixed `2026-12-24`) |
| Publish a task | `python scripts/run_task.py --task celery_app.tasks.system.ping --wait` | Supports `--args`, `--kwargs`, `--queue`, `--priority`, `--countdown`, `--expires`, `--headers`, `--progress`, `--status`, `--revoke`, `--forget` |
| Priority demo | `python scripts/demo_priority.py --lane high_priority --bulk 5 --critical 2` | Requires 0 existing consumers on `--lane` (or `--force`) |
| Inspect queue depths | `python scripts/check_queues.py` | Passive declare; reports `messages` + `consumers` (no `unacked` column — AMQP 0-9-1 `Queue.DeclareOk` has no unacked count; `B4` fixed `2026-12-24T01:35Z`) |
| Provision hardened vhost | `./scripts/setup_rabbitmq.sh` | Creates `celery_vhost` + `celery_user` without modifying `/` |
| Generate demo mTLS certs | `./scripts/gen_certs.sh` | Outputs to `deploy/certs/` (gitignored; sandbox only) |
| Replay dead letters | `python scripts/replay_dead_letter.py --limit 10` | Routes to `x-first-death-queue` (fallback `x-death[0]['queue']`, then `default`); `--target-queue` overrides. Preserves `content_encoding`/`correlation_id`/`priority` and confirms publish before ack (`B5` fixed `2026-12-24T01:35Z`) |
| Unit suite (offline) | `python -m pytest -q -m unit` | Passes `68/68` with RabbitMQ & Redis stopped (`B1`/`B7` resolved `2026-12-24T01:21Z`; re-verified post-`B3`–`B6` at `2026-12-24T01:33:54Z` and post-`B2`/`B8` at `2026-12-24T01:46Z`: `68 passed, 21 deselected`, exit `0`); also `68/68` with `CELERY_RESULT_BACKEND=redis://localhost:26379/0` |
| Integration suite | `python -m pytest -q -m integration` | 2 Redis backend tests |
| Full e2e + slow suite (isolated) | `python -m pytest -m "e2e or slow" -q -rsx` | Needs broker, Redis, and 4 worker lanes; fresh post-`B3`–`B6` result with isolated RabbitMQ `4.4.0` (`25672`) + Redis `7.4.11` (`26379`) at `2026-12-24T01:34:58Z`–`01:35:19Z`: `19 passed, 70 deselected`, exit `0` |
| Full e2e harness | `./scripts/run_e2e.sh --tier full` | Stops workers/Beat on exit; leaves containers up |

### Environment Variables (`.env.example` + Code-Read Variables)

| Variable | Default | Used By |
|---|---|---|
| `RABBITMQ_HOST` / `RABBITMQ_PORT` | `localhost` / `5672` (`5671` when `CELERY_TLS=1` in `config.py`) | `config.py`, `scripts/*`, `tests/helpers.py` |
| `RABBITMQ_USER` / `RABBITMQ_PASSWORD` / `RABBITMQ_VHOST` | `guest` / `guest` / `/` | `config.py`, `scripts/*`, `tests/helpers.py` |
| `CELERY_BROKER_URL` | derived | `config.py:38` and `pika_connection.py` (overrides `RABBITMQ_*`; honoured by pika scripts/helpers — `B8` fixed) |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/0` | `config.py`, `core/{idempotency,counters}.py`, `tasks/{system,priority}.py` |
| `QUEUE_TYPE` | `classic` | `routing.py:68` (`classic` or `quorum`) |
| `CELERY_TLS` | `0` | `config.py:42,58` (`amqps://` + `broker_use_ssl`) |
| `TLS_CA_CERT` / `TLS_CLIENT_CERT` / `TLS_CLIENT_KEY` | `deploy/certs/{ca,client,client-key}.pem` | `config.py:74-76` |
| `TASK_PAYLOAD_KEY` | *(unset — raises `PayloadError`)* | `security.py:20,29` |
| `FETCH_ALLOWED_HOSTS` | `example.com,api.example.com` | `tasks/io.py:35` |
| `CELERY_LOG_LEVEL` / `CELERY_CONCURRENCY` / `CELERY_QUEUES` / `CELERY_WORKER_NAME` | `info` / `1` / *(all 5 work lanes)* / `worker@%h` | `start_worker.sh`, `start_beat.sh`, `logging.py` |
| `CELERY_POOL` / `CELERY_MAX_TASKS_PER_CHILD` / `CELERY_PREFETCH_MULTIPLIER` | `prefork` / `100` / *(config default)* | `start_worker.sh:36-38` |
| `CELERY_BEAT_TEST` | `0` | `config.py:219` (adds 2s `test-tick` entry for `test_beat_fires`) |
| `FLOWER_PORT` / `FLOWER_BASIC_AUTH` | `5555` / *(unset)* | `start_flower.sh` |
| `RABBITMQ_CONTAINER` / `REDIS_CONTAINER` / `CELERY_VHOST` / `CELERY_USER` / `CELERY_USER_PASSWORD` / `CELERY_MONITORING_TAG` | `rabbitmq` / `celery-redis` / `celery_vhost` / `celery_user` / *(generated)* / `0` | `_common.sh`, `setup_rabbitmq.sh` |

### Next Actions (Post-Audit Follow-Ups, In Priority Order)

1. **Offline unit gate (`B1`) — RESOLVED `2026-12-24T01:21Z`:** `record_execution(HEARTBEAT_COUNTER_ID, client=_redis())` wired in `src/celery_app/tasks/periodic.py:61`; `python -m pytest -q -m unit` passes `68/68` offline (and `68/68` with `CELERY_RESULT_BACKEND=redis://localhost:26379/0`).
2. **Clean-room CI (`B2`) — RESOLVED `2026-12-24T01:40Z`–`01:40:24Z`:** protocol-level AMQP/Redis readiness probes in `_common.sh`, `CI=true`/`SKIP_COMPOSE=1` opt-out of `docker compose up -d` in `run_e2e.sh` + workflow, and `-u rabbitmq` for local RabbitMQ `docker exec` (`setup_rabbitmq.sh`). Verified via `CI=true ... ./scripts/run_e2e.sh --tier full` against disposable containers on isolated ports → exit `0`, `19 passed, 70 deselected in 21.31s`. Live GitHub Actions run remains a `B10` boundary.
3. **Fix verified code & test defects (`B3`–`B6`) — RESOLVED `2026-12-24T01:35Z`:** renamed `task_log_format` → `worker_task_log_format` (`logging.py:189`, `test_config.py:112-113`); removed the always-zero `unacked` key/column from `check_queues.py` and updated `test_queues.py`; fixed `replay_dead_letter.py` (`x-first-death-queue` / `x-death[0]['queue']`, preserved `content_encoding`/`correlation_id`/`priority`, publisher confirms before `basic_ack`) and rewrote `test_dead_letter_replay` around a real worker-rejected Celery v2 message; set `task_acks_on_timeout=True` and corrected `config.py` comments for both ack/timeout and `confirm_publish` semantics. Fresh gates: offline `python -m pytest -q -m unit` → exit `0`, `68 passed, 21 deselected` (`01:33:54Z`); isolated full e2e+slow `python -m pytest -m "e2e or slow" -q -rsx` → exit `0`, `19 passed, 70 deselected` (`01:34:58Z`–`01:35:19Z`). **(`B7` test fixes — 3 `@pytest.mark.unit` markers, isolated `test_result_backend_is_redis`, `conftest.py:49` `not redis_ok`, dead lines removed from `tests/helpers.py` — RESOLVED `2026-12-24T01:21Z`.)**
4. **Deferred / remaining boundaries (`B8`–`B10`):** `B8` is resolved (`CELERY_TLS`/`CELERY_BROKER_URL` honoured by `verify_setup.sh`, `check_queues.py`, `replay_dead_letter.py`, `tests/helpers.py`; `test_dead_letter_replay` inherits `QUEUE_TYPE`). `B9` items (`task_annotations`, `broker_heartbeat`, explicit `broker_pool_limit`, Compose `flower`/`worker`/`TLS` profiles, `x-payload-key`/`x-tenant`) are explicitly out of scope by decision (no scope creep). `B10` boundaries remain unverified: worker-lost redelivery, hard `TimeLimitExceeded` runtime path, full `QUEUE_TYPE=quorum` e2e (blocked by `x-max-priority` support on RabbitMQ `4.4.0` quorum queues), Redis restart mid-workflow, live Flower UI, `start_beat.sh` PID guard, verbatim host Compose run, and live GitHub Actions CI.
