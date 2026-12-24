# 9 — Celery with RabbitMQ (end-to-end reference)

A complete, test-covered implementation of everything Chapter 5 teaches:
broker and result-backend configuration, task design and code layout, worker
monitoring, priority lanes, retries and dead-lettering, result storage and
retrieval, multi-lane distribution, periodic scheduling with Beat, and security
hardening — all wired through a **real RabbitMQ broker** and a **Redis** result
backend.

The design in one sentence: **RabbitMQ carries work, Redis carries state.**

> Two invariants drive every decision:
> 1. `rpc://` was replaced by Redis because an RPC backend ties a result to one
>    client connection, dies with the broker, ignores `result_expires` and
>    cannot do chords.
> 2. One queue per **execution profile**, not one queue per task. Queue
>    isolation (`-Q`) is what makes priority and scaling real.

---

## Quickstart

```bash
# 1. Broker + result backend
docker compose up -d
docker compose ps                     # rabbitmq (5672, 15672) + celery-redis (6379)

# 2. Python dependencies
python -m pip install -r requirements.txt

# 3. Verify the wiring (broker -> queues -> worker -> result)
./scripts/start_workers.sh &          # all four lanes
./scripts/verify_setup.sh             # exits 0 when ping/pong round-trips

# 4. Publish something
python scripts/run_task.py --task celery_app.tasks.system.ping --wait
python scripts/run_task.py --task celery_app.tasks.math.add --args '[4, 4]' --wait
python scripts/run_task.py --task celery_app.tasks.system.progress_task --args '[5, 0.5]' --progress

# 5. Everything, from a clean checkout, in one command
./scripts/run_e2e.sh --tier full      # tiers: fast (default/io lanes) | full (all)
```

`run_e2e.sh` runs `docker compose up -d` unless `CI=true` or
`SKIP_COMPOSE=1`. In GitHub Actions the workflow provides RabbitMQ/Redis
service containers and the harness waits with protocol-level AMQP/Redis
readiness probes instead of container-name-specific `docker exec` calls, so
the same script works locally and in clean-room CI.

Offline unit suite (no broker, no Redis, no worker):

```bash
python -m pytest -q -m unit
```

---

## Architecture

```text
  PRODUCERS                        RABBITMQ 4.x (broker)
  ─────────                        ─────────────────────
  run_task.py / client.py  ──────► exchange: celery (direct)
  (app.send_task)                  ├─ default        rk task.default   (+DLX)
                                   ├─ high_priority  rk task.high      x-max-priority=10
  celery beat ───────────────────► ├─ low_priority   rk task.low       x-max-priority=10
  (same exchanges/queues)          ├─ io             rk task.io        x-max-length=10000
                                   └─ cpu            rk task.cpu
                                   exchange: celery.dlx (direct)
                                    └─ dead_letter   rk task.dead      (terminal)

  WORKER LANES (one process each)   RESULT / STATE STORE
  ──────────────────────────────    ────────────────────
  high        -Q high_priority      Redis ◄── results (result_expires=3600)
  default_io  -Q default,io         Redis ◄── idempotency keys (celery_once:*)
  cpu         -Q cpu                Redis ◄── execution counters, demo lists
  low         -Q low_priority

  acks: late · on failure nack(requeue=False) ──► celery.dlx ──► dead_letter
  Flower :5555 ◄── worker/task events (worker_send_task_events = True)
```

`dead_letter` is **never** consumed by a normal worker: a worker that did would
re-execute poison messages and dead-letter them again, forever. It is drained
by `scripts/replay_dead_letter.py` (or a dedicated `dead@host` inspector).

### Lane table (single source of truth: `src/celery_app/routing.py`)

| Lane | Queues (`-Q`) | Concurrency | Prefetch | Pool |
|---|---|---|---|---|
| `high` | `high_priority` | 5 | 1 | prefork |
| `default_io` | `default,io` | 4 | 2 | prefork |
| `cpu` | `cpu` | 2 | 1 | prefork |
| `low` | `low_priority` | 2 | 2 | prefork |

`scripts/start_workers.sh` reads this table from `python -m celery_app.lanes`, so
the shell and Python cannot drift. A Celery worker has exactly one prefetch
multiplier and one pool, which is why a lane is a separate process.

---

## Project layout

```text
9-Celery-with-RabbitMQ/
├── docker-compose.yml            # rabbitmq (5672, 15672) + redis (6379)
├── .env.example                  # every environment variable, documented
├── pyproject.toml                # deps, pytest markers, pythonpath
├── src/celery_app/
│   ├── app.py                    # the single canonical Celery app
│   ├── config.py                 # env-driven settings + beat schedule
│   ├── routing.py                # exchanges, queues, routes, lanes (one truth)
│   ├── topology.py               # declares exchanges/queues/bindings
│   ├── lanes.py                  # prints the lane table for shell scripts
│   ├── logging.py                # structured logs + lifecycle signals
│   ├── client.py                 # submit / wait / status / revoke / forget
│   ├── security.py               # Fernet payload encryption
│   ├── pika_connection.py        # shared URL/TLS resolution for pika scripts + tests
│   ├── core/                     # idempotency, retry, timing, counters, validation
│   └── tasks/                    # math, system, io, data, priority, workflows, periodic
├── scripts/                      # start_*, check_queues, run_task, replay, setup, verify, run_e2e
├── deploy/                       # rabbitmq.conf.example (TLS), Dockerfile (worker image)
├── logs/                         # runtime output (gitignored)
└── tests/                        # unit + integration + e2e (see Testing)
```


## Task catalogue

| Task | Name | Lane | Demonstrates |
|---|---|---|---|
| `ping()` | `system.ping` | `default` | setup verification, cheapest round-trip |
| `echo(payload)` | `system.echo` | `default` | JSON round-trip |
| `slow_task(seconds)` | `system.slow_task` | `default` | soft/hard time limits (`soft_time_limit=2`, `time_limit=5`) |
| `progress_task(steps, delay)` | `system.progress_task` | `default` | `PROGRESS` state + `update_state` |
| `fail_then_succeed(key, fail_times)` | `system.fail_then_succeed` | `default` | `bind=True`, `self.retry`, backoff with jitter |
| `always_fails()` | `system.always_fails` | `default` | terminal failure → DLQ |
| `stale_task(label)` | `system.stale_task` | `default` | `expires=` proves expired work never runs |
| `send_email(to, subject, body)` | `io.send_email` | `io` | input validation, JSON-safe receipt |
| `process_image(path, width)` | `io.process_image` | `io` | `@timed`, execution counter |
| `fetch_url(url)` | `io.fetch_url` | `default` | SSRF guard: https + allow-list |
| `decrypt_and_process(token)` | `io.decrypt_and_process` | `default` | Fernet payload decryption |
| `fetch_data(seed)` | `data.fetch_data` | `default` | pipeline step 1 |
| `transform_data(rows)` | `data.transform_data` | `cpu` | pure function, retry-safe |
| `aggregate(rows)` | `data.aggregate` | `cpu` | CPU-bound work, execution counter |
| `store_data(rows)` | `data.store_data` | `default` | pipeline step 3 |
| `run_pipeline(seed)` | `data.run_pipeline` | `default` | `chain` with an immutable first signature |
| `critical_task(label)` | `priority.critical_task` | `high_priority` | priority 9 |
| `normal_task(label)` | `priority.normal_task` | `default` | priority 5 |
| `bulk_task(label)` | `priority.bulk_task` | `low_priority` | priority 1 |
| `summarize(results)` | `workflows.summarize` | `default` | chord fan-in callback |
| `run_chord(values)` | `workflows.run_chord` | `default` | group fan-out + chord |
| `heartbeat(slot)` | `periodic.heartbeat` | `default` | Beat interval job, idempotent per minute |
| `cleanup(bucket, slot, fail_times)` | `periodic.cleanup` | `low_priority` | cron job with retry + idempotency |
| `daily_report(day)` | `periodic.daily_report` | `low_priority` | daily cron, idempotent per day |

Every name is prefixed with `celery_app.tasks.`. Producers publish by name
(`app.send_task`) and never import worker code.


---

## Configuration (environment)

| Variable | Default | Used by |
|---|---|---|
| `RABBITMQ_HOST` / `RABBITMQ_PORT` | `localhost` / `5672` | broker URL builder |
| `RABBITMQ_USER` / `RABBITMQ_PASSWORD` | `guest` / `guest` | broker URL builder |
| `RABBITMQ_VHOST` | `/` | broker URL builder (`celery_vhost` for the hardened profile) |
| `CELERY_BROKER_URL` | derived | overrides every `RABBITMQ_*` variable (Celery app, `verify_setup.sh`, `check_queues.py`, `replay_dead_letter.py`, `tests/helpers.py`) |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/0` | result backend + idempotency/execution keys |
| `QUEUE_TYPE` | `classic` | `x-queue-type` for every queue (`quorum` opt-in) |
| `CELERY_TLS` | `0` | `amqps://…:5671` + `broker_use_ssl` (also honoured by pika scripts/tests) |
| `TLS_CA_CERT` / `TLS_CLIENT_CERT` / `TLS_CLIENT_KEY` | `deploy/certs/*.pem` | mutual TLS |
| `CI` / `SKIP_COMPOSE` | `false` / unset | skips `docker compose up -d` in `run_e2e.sh` when `true`/`1` |
| `TASK_PAYLOAD_KEY` | – | Fernet key for `security.encrypt` / `decrypt_and_process` |
| `FETCH_ALLOWED_HOSTS` | `example.com,api.example.com` | `fetch_url` SSRF allow-list |
| `CELERY_LOG_LEVEL` | `info` | worker/beat log level |
| `CELERY_CONCURRENCY` / `CELERY_QUEUES` | `1` / work lanes | `start_worker.sh` defaults |
| `FLOWER_PORT` / `FLOWER_BASIC_AUTH` | `5555` / – | Flower |
| `CELERY_BEAT_TEST` | `0` | adds a 2-second entry used by `test_beat_fires` |

Swapping the backend for SQLite (`CELERY_RESULT_BACKEND=db+sqlite:///results.sqlite`)
works for an offline demo, but Redis stays the default: SQLite has no TTL, no
atomic `SET NX`, and chords are not reliable on it.

---

## Chapter 5 → implementation map

| Section | Topic | Where | Proof |
|---|---|---|---|
| 5.1 | broker + task + worker loop | `app.py`, `tasks/system.py`, `start_worker.sh` | `verify_setup.sh`, `test_e2e.py::test_echo` |
| 5.2 | install, broker **and backend**, production defaults | `config.py`, `docker-compose.yml`, `.env.example`, `verify_setup.sh` | `test_config.py`, `test_e2e.py::test_countdown_expiry` |
| 5.3 | task design, modules, helpers, idempotency | `tasks/*`, `core/*`, `tests/helpers.py` | `test_tasks.py`, `test_idempotency.py` |
| 5.4 | monitoring: queue depth, timing, progress, logs, pools | `check_queues.py`, `core/timing.py`, `logging.py`, `start_flower.sh` | `test_queues.py`, `test_timing.py`, `test_e2e.py::test_progress`, `::test_failure_logged`, `::test_queue_depth` |
| 5.5 | priority queues | `routing.py`, `tasks/priority.py`, `demo_priority.py` | `test_routing.py`, `test_e2e.py::test_priority_order` |
| 5.6 | retries, failure handling, dead-lettering | `core/retry.py`, `routing.py` (DLX), `tasks/system.py`, `replay_dead_letter.py` | `test_retries.py`, `test_e2e.py::test_retry_then_success`, `::test_dead_letter`, `::test_dead_letter_replay` |
| 5.7 | storing and retrieving results | `config.py`, `client.py`, `tasks/workflows.py`, `run_task.py` | `test_results.py`, `test_e2e.py::test_started_state`, `::test_chord` |
| 5.8 | distributing across workers/hosts | `routing.py` (`LANES`), `lanes.py`, `start_workers.sh`, `deploy/Dockerfile` | `test_config.py::test_prefetch_multiplier_per_lane`, `test_e2e.py::test_burst_all_succeed_once`, `::test_soft_time_limit` |
| 5.9 | Beat scheduling | `config.py` (`BEAT_SCHEDULE`), `tasks/periodic.py`, `start_beat.sh` | `test_config.py::test_beat_*`, `test_tasks.py::test_periodic_task_is_idempotent`, `test_e2e.py::test_periodic_retry`, `::test_beat_fires` |
| 5.10 | security and abuse resistance | `security.py`, `pika_connection.py`, `setup_rabbitmq.sh`, `gen_certs.sh`, `deploy/rabbitmq.conf.example`, bounded `io` queue | `test_security.py`, `test_config.py::test_no_guest_credentials_when_user_set`, `::test_tls_env_switches_to_amqps` |


---

## Chapter errata applied here

The chapter is the specification for *topics*, not syntax. Where following it
literally breaks, this project uses the corrected form:

| # | Chapter (5.x) | Correction |
|---|---|---|
| E1 | 5.5 "lower priority value = higher priority" | That is **Redis**. On RabbitMQ **higher numbers are more urgent** (`priority=9` before `priority=0`), bounded by the queue's `x-max-priority`. |
| E2 | 5.5 "workers pick from the highest priority queue first" | Not guaranteed across queues. Isolation comes from **separate workers per lane**; ordering comes from message priority *inside* a queue. |
| E3 | 5.9 `hard_time_limit=…` | There is no such task option. Use `soft_time_limit=…, time_limit=…`. |
| E4 | 5.9 `pip install celery[beat]` | Beat ships with Celery; there is no `celery[beat]` extra and no `celery-beat` package. |
| E5 | 5.9 "Beat stores its schedule in Redis" | The default `PersistentScheduler` keeps last-run times in a local `shelve` file (`--schedule=logs/celerybeat-schedule`). A DB-backed schedule needs `django-celery-beat`. |
| E6 | 5.10 `CELERYD_LOG_LEVEL` | Pre-4.0 name. `worker_log_level` is not a Celery 5.7 setting either — pass `--loglevel` (or set `CELERY_LOG_LEVEL` for the helper scripts). |
| E7 | 5.7 `from celeryconfig import app` | A config module holds settings only; the app lives in `celery_app/app.py`. |
| E8 | 5.5 `task_queues` as dicts | Works, but `kombu.Queue(Exchange(...), queue_arguments=...)` is unambiguous and is what `x-max-priority`/DLX need. |
| E9 | 5.4 unguarded `queue_declare(passive=True)` | Raises `ChannelClosedByBroker` and closes the channel. `check_queues.py` reopens a channel per queue. |
| E10 | 5.4/5.6 `basic_nack(requeue=True)` | Immediate requeue is a hot retry loop. Use Celery `countdown`/backoff (or TTL + DLX). |
| E11 | 5.5 exchange named `default` | RabbitMQ's *default* exchange is the nameless `""`; a named `default` exchange is a normal direct exchange. |
| E12 | 5.7 `print(result.result)` right after `delay()` | `None` until the backend has the result. Use `get(timeout=…)` or poll the state. |
| E13 | 5.2 "Celery 5.x supports Python 3.7+" | This project pins **Celery 5.7 + Python 3.13** (`requires-python = ">=3.13"`). |
| E14 | 5.10 "RabbitMQ supports audit logging" | No general audit-log plugin exists. Use broker logs, `rabbitmq_event_exchange` and structured worker logs. |
| E15 | 5.1 `pip install pika  # for RabbitMQ integration` | Celery does not use pika; `pyamqp://` goes through Kombu's `amqp`. Pika is only used by chapters 1-8 and by standalone helpers (`check_queues.py`, `replay_dead_letter.py`, `demo_priority.py`, tests). |
| E16 | 5.10 `x-overflow: reject-publish-dlq` | Quorum-queue only. Classic queues accept `drop-head` / `reject-publish`; the `io` lane uses `reject-publish` plus publisher confirms. |
| E17 | 5.6 `task_acks_on_failure_or_timeout` | Deprecated in Celery 5.7; this project sets `task_acks_on_failure=False` (normal failures are dead-lettered) and `task_acks_on_timeout=True` (hard timeouts are acknowledged/dropped instead of requeued in a loop). |

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `PRECONDITION_FAILED - inequivalent arg 'x-max-priority'` | A queue already exists with different arguments (queue arguments cannot change in place) | `docker exec -u rabbitmq rabbitmq rabbitmqctl delete_queue <name>` (or the UI) and restart the worker so `routing.py` re-declares it. |
| Tasks stay `PENDING` forever | No worker consumes that lane | `celery -A celery_app.app inspect active_queues`, then `./scripts/start_workers.sh`. |
| `dead_letter` stays empty after a failure | The dead-letter binding was never declared (no worker consumes it) | `python -m celery_app.topology` (also run by `start_worker.sh`). |
| Dead-letter lane grows non-stop | A worker is consuming `dead_letter` | Never pass `dead_letter` in `-Q`; drain it with `scripts/replay_dead_letter.py`. |
| `STARTED` is never observed | `task_track_started` disabled | It is `True` in `config.py`; check the worker imported `celery_app.config`. |
| Chord callback never fires | Result backend is `rpc://` | Use Redis (`CELERY_RESULT_BACKEND`); chords need a persistent backend. |
| Priorities appear ignored | The queue has no `x-max-priority`, or the worker prefetched | Declare the lane with `x-max-priority` (see `routing.py`) and use `--prefetch-multiplier 1` on that lane. |
| Two copies of every periodic task | Two Beat instances | `start_beat.sh` refuses to start when its PID file is live; run exactly one Beat. |
| Redis connection refused in tests | Redis is not running | `docker compose up -d`. e2e/integration tests then skip with an explicit reason instead of hanging. |
| `verify_setup.sh` / pika scripts connect to the wrong port with TLS or a custom URL | `CELERY_BROKER_URL` / `CELERY_TLS` / cert paths are not set consistently | Export `CELERY_TLS=1` (defaults to `5671`) or `CELERY_BROKER_URL=…`, plus `TLS_CA_CERT`/`TLS_CLIENT_CERT`/`TLS_CLIENT_KEY` for mTLS; all helper scripts share `pika_connection.py` resolution. |
| CI harness fails trying to start Compose or `docker exec` containers by name | GitHub Actions uses differently named service containers | The workflow sets `CI=true` / `SKIP_COMPOSE=1`; `_common.sh` uses protocol probes, so no container names are needed. |
| Windows/WSL: `scripts/*.sh` fails | Bash helpers | Use WSL or Git-Bash, or run the equivalent `celery -A celery_app.app …` commands directly. |

---

## Testing

| Tier | Marker | Needs broker | Needs worker | Command |
|---|---|---|---|---|
| Unit | `unit` | no | no | `python -m pytest -q -m unit` |
| Integration | `integration` | Redis (and broker for some) | no | `python -m pytest -q -m integration` |
| E2E | `e2e` | yes | yes | `./scripts/run_e2e.sh --tier fast` |
| Full E2E + slow | `e2e` / `slow` | yes | yes | `./scripts/run_e2e.sh --tier full` |
| Clean-room CI | all | service containers | yes | `.github/workflows/celery-e2e.yml` (sets `CI=true`; skips Compose) |

Rules the suite follows:

* no bare `sleep` for correctness — `helpers.wait_for_result` polls to a deadline;
* one queue state per test — `purge_queues()` first;
* eager mode is reset by the `broker_app` fixture, never left on;
* assertions are about observable state (`AsyncResult.state`, queue depth,
  dead-letter contents), never the absence of an exception.

The test-first red/green transcripts were produced while building this
implementation and have been pruned from the working tree; `PLANS.md` §6.2
preserves the audit summary and counts.

---

## Deliberately out of scope

Kubernetes manifests, RabbitMQ cluster formation, `django-celery-beat`,
Prometheus/Grafana dashboards, a production web UI and rewrites of chapters 1-8.
Also deliberately deferred: `task_annotations` rate limits, explicit
`broker_heartbeat`/`broker_pool_limit` settings, Compose `flower`/`worker`/TLS
profiles, and custom `x-tenant`/`x-payload-key` headers. Each is a named
extension point, not a gap. Chapters 1-8 keep working unchanged against
`guest@localhost/`.
