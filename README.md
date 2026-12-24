<p align="center">
  <img src="rabbitmq-logo.gif" alt="RabbitMQ">
</p>

# RabbitMQ Project — examples 1–9

A hands-on RabbitMQ learning project with nine progressive examples, from a first producer/consumer app through exchange types, routing patterns, request/reply, advanced exchange options, and finally a full **Celery + RabbitMQ** pipeline. Examples 1–8 use the [Pika](https://pika.readthedocs.io/) Python client and connect to RabbitMQ at `localhost:5672`; example 9 uses Celery with RabbitMQ as the broker and Redis as the result backend. Examples 1–8 adapt the companion code of the **jumpstartCS** RabbitMQ video tutorial series, and example 9 implements Chapter 5 of Walter Oliveira's book *Python with RabbitMQ* — see [Sources](#sources) below.

## High-Level Overview

| # | Directory | Pattern / Exchange Type | What it demonstrates |
|---|-----------|-------------------------|----------------------|
| 1 | `1-FIRST-RABBITMQ-APP/` | Default (unnamed) exchange | First producer/consumer app publishing to a durable `letterbox` queue. |
| 2 | `2-COMPETING-CONSUMERS/` | Default (unnamed) exchange | Competing consumers: multiple workers share one queue and each message is processed by exactly one consumer. |
| 3 | `3-PUB-SUB/` | Fanout exchange | Publish/subscribe broadcasting: one message is copied to every bound queue. |
| 4 | `4-ROUTING/` | Direct exchange | Selective routing using exact routing-key / binding-key matches. |
| 5 | `5-TOPICS/` | Topic exchange | Pattern-based routing with `*` (one word) and `#` (zero or more words) wildcards. |
| 6 | `6-REQUEST-REPLY/` | Default exchange + `reply_to` | Request/reply (RPC) pattern using correlation IDs and a temporary callback queue. |
| 7 | `7-OTHER-EXCHANGES/` | Headers, exchange-to-exchange, consistent-hash | Headers-based routing, composing exchanges, and consistent-hash distribution. |
| 8 | `8-Exchange-Options/` | Alternate, dead-letter, manual ack | Alternate exchange fallback, dead-letter exchange on TTL expiry, and manual acknowledgement/rejection. |
| 9 | `9-Celery-with-RabbitMQ/` | Celery + RabbitMQ + Redis | Task queues end to end: routing/priority lanes, retries + dead-lettering, results API, worker distribution, Beat, security. |

### Chapter 9 — Celery in one paragraph

[`9-Celery-with-RabbitMQ/`](9-Celery-with-RabbitMQ/README.md) is the largest
example and the only one with a test suite. RabbitMQ carries the work (routing
keys, priority lanes, dead-lettering) and Redis carries the state (results,
idempotency keys). A single command brings the whole stack up:

```bash
cd 9-Celery-with-RabbitMQ
docker compose up -d                  # rabbitmq + redis
./scripts/run_e2e.sh --tier full      # lanes, Beat, pytest, teardown
```

Its architecture, lane table, chapter-5 → code map, errata and troubleshooting
live in [`9-Celery-with-RabbitMQ/README.md`](9-Celery-with-RabbitMQ/README.md);
the test-first implementation plan is
[`9-Celery-with-RabbitMQ/PLANS.md`](9-Celery-with-RabbitMQ/PLANS.md).

Beyond the book chapter itself, the example adds queue monitoring and
structured logging, retries/dead-lettering, Beat scheduling, and security
hardening; each area is traced back to a numbered phase and verification gate
in [`9-Celery-with-RabbitMQ/PLANS.md`](9-Celery-with-RabbitMQ/PLANS.md).

---

## Sources

Two primary sources feed this repository:

- 📖 **Book** — Walter Oliveira, *Python with RabbitMQ: Scalable messaging
  with Python* (2025). Module 9 implements the book's **Chapter 5 — "Managing
  Asynchronous Tasks with Celery"** (PDF pp. 400–519); a converted Markdown
  copy ships inside the chapter at
  [`Chapter 5 - Managing Asynchronous Tasks with Celery.md`](<9-Celery-with-RabbitMQ/Chapter 5 - Managing Asynchronous Tasks with Celery.md>).
  Several chapter snippets are outdated or incorrect for current Celery and
  RabbitMQ versions, so verified corrections are tracked in the [chapter errata
  table](9-Celery-with-RabbitMQ/README.md#chapter-errata-applied-here) and the
  audit ledger [`PLANS.md`](9-Celery-with-RabbitMQ/PLANS.md).
- ▶️ **Video series (modules 1–8)** — the Pika-based examples follow the
  **jumpstartCS** RabbitMQ tutorial series by Brian Delaney
  ([youtube.com/@jumpstartcs](https://www.youtube.com/@jumpstartcs)). The
  accompanying code for that series lives in
  [delaneybrian/jumpstartCS-rabbitmq-python](https://github.com/delaneybrian/jumpstartCS-rabbitmq-python),
  whose module folders (`1-First-RabbitMQ-App` … `8-Exchange-Options`) map
  one-to-one onto directories 1–8 of this repository. Those examples are
  adapted here with expanded documentation and expected outputs; module 9
  (Celery) goes beyond the video series and is driven by the book chapter
  instead.

---

## Table of Contents

- [High-Level Overview](#high-level-overview)
  - [Chapter 9 — Celery in one paragraph](#chapter-9--celery-in-one-paragraph)
- [Sources](#sources)
- [Prerequisites](#prerequisites)
- [Common setup — run RabbitMQ](#common-setup--run-rabbitmq)
- [1-FIRST-RABBITMQ-APP — First producer/consumer app](#1-first-rabbitmq-app--first-producerconsumer-app)
- [2-COMPETING-CONSUMERS — Competing consumers](#2-competing-consumers--competing-consumers)
- [3-PUB-SUB — Publish/subscribe (fanout exchange)](#3-pub-sub--publishsubscribe-fanout-exchange)
- [4-ROUTING — Direct exchange routing](#4-routing--direct-exchange-routing)
- [5-TOPICS — Topic exchange](#5-topics--topic-exchange)
- [6-REQUEST-REPLY — Request/reply pattern](#6-request-reply--requestreply-pattern)
- [7-OTHER-EXCHANGES — Headers, exchange-to-exchange, consistent-hash](#7-other-exchanges--headers-exchange-to-exchange-consistent-hash)
- [8-Exchange-Options — Alternate, dead-letter, manual ack](#8-exchange-options--alternate-dead-letter-manual-ack)
- [9-Celery-with-RabbitMQ — Celery task queues end-to-end](#9-celery-with-rabbitmq--celery-task-queues-end-to-end)
- [Diagrams index](#diagrams-index)
- [Commands reference](#commands-reference)
- [License / notes](#license--notes)
- [Acknowledgements](#acknowledgements)

---

## Prerequisites

- **Python 3.13 or newer** (see the root [`.python-version`](.python-version)).
- **[Pika](https://pika.readthedocs.io/)**, the RabbitMQ Python client:

  ```bash
  python -m pip install pika
  ```

- **RabbitMQ** reachable at `localhost:5672` with the default `guest` / `guest` credentials.

All examples use Pika's defaults: port `5672`, virtual host `/`, username/password `guest` / `guest`.

---

## Common setup — run RabbitMQ

The recommended way to run RabbitMQ locally is with Docker:

```bash
docker run -d --hostname my-rabbit --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If a container named `rabbitmq` already exists, start it instead:

```bash
docker start rabbitmq
```

The management UI is available at <http://localhost:15672> (default credentials `guest` / `guest`).

For alternative setups and macOS/Docker-specific help, see the [RabbitMQ installation guide](./install-rabbitmq-macos-docker.md).

> **Note:** Run each example's consumer before its producer, leave the consumer running, and press `Ctrl+C` to stop it. Message bodies are published as strings but printed as Python `bytes`, so received output includes the `b'...'` prefix.

---

## 1-FIRST-RABBITMQ-APP — First producer/consumer app

**Files:** [`producer.py`](1-FIRST-RABBITMQ-APP/producer.py) · [`consumer.py`](1-FIRST-RABBITMQ-APP/consumer.py)

This is the simplest RabbitMQ app: one producer publishes a single message and one consumer receives it.

### How it works

Both scripts declare a durable queue named `letterbox` using the default (unnamed) exchange, which is a direct exchange with no name. A message published to the default exchange with `routing_key='letterbox'` is delivered directly to the queue named `letterbox`.

| Component | Configuration |
|-----------|---------------|
| Exchange | Default exchange (direct, no name) |
| Queue | Durable `letterbox` |
| Routing key | `letterbox` |
| Acknowledgement | `auto_ack=True` |

### Producer (`producer.py`)

1. Connects to RabbitMQ at `localhost`.
2. Declares the durable `letterbox` queue.
3. Publishes `Hello this is my first message!` to the default exchange with routing key `letterbox`.
4. Prints the sent message and closes the connection.

### Consumer (`consumer.py`)

1. Connects and declares the same durable `letterbox` queue.
2. Registers `on_message_received`, which prints the message body.
3. Consumes with `auto_ack=True` and blocks in `start_consuming()`.

### Run

```bash
# Terminal 1
python 1-FIRST-RABBITMQ-APP/consumer.py

# Terminal 2
python 1-FIRST-RABBITMQ-APP/producer.py
```

Expected consumer output:

```text
Starting Consuming
received new message: b'Hello this is my first message!'
```

---

## 2-COMPETING-CONSUMERS — Competing consumers

**Files:** [`producer.py`](2-COMPETING-CONSUMERS/producer.py) · [`consumer.py`](2-COMPETING-CONSUMERS/consumer.py)

Demonstrates the **competing consumers** pattern: multiple worker consumers share a single queue, and each message is delivered to exactly one consumer (the one that is free to process it).

### How it works

The producer publishes messages in a loop to the durable `letterbox` queue via the default exchange. Each consumer acknowledges a message only after finishing processing it, so RabbitMQ redelivers unacknowledged messages to another available consumer if a worker dies mid-processing.

| Component | Configuration |
|-----------|---------------|
| Exchange | Default exchange (direct, no name) |
| Queue | Durable `letterbox` |
| Prefetch | `prefetch_count=1` (one unacknowledged message per worker at a time) |
| Acknowledgement | Manual (`basic_ack` after processing) |

### Producer (`producer.py`)

Publishes `Sending messageId: N` repeatedly with a random 1–4 second pause between messages. Runs until interrupted.

### Consumer (`consumer.py`)

- Declares `letterbox` as durable.
- Sets `basic_qos(prefetch_count=1)` so it receives one message at a time.
- Simulates work with a random 1–6 second sleep, then calls `basic_ack` to settle the delivery.
- Prints the received message and processing time.

### Run

```bash
# Terminal 1
python 2-COMPETING-CONSUMERS/consumer.py

# Terminal 2 (optional second worker)
python 2-COMPETING-CONSUMERS/consumer.py

# Terminal 3
python 2-COMPETING-CONSUMERS/producer.py
```

With two workers running, observe that each message is processed by only one of them.

---

## 3-PUB-SUB — Publish/subscribe (fanout exchange)

**Files:** [`producer.py`](3-PUB-SUB/producer.py) · [`firstconsumer.py`](3-PUB-SUB/firstconsumer.py) · [`secondconsumer.py`](3-PUB-SUB/secondconsumer.py)

Demonstrates the **publish/subscribe pattern** using a RabbitMQ **fanout exchange**. A fanout exchange broadcasts every message it receives to **all queues bound to it**, ignoring the routing key.

### Workflow diagram

```mermaid
flowchart TD
    P["producer.py"]
    E["pubsub exchange<br/>fanout"]
    Q1[("Server-named queue 1<br/>exclusive, temporary")]
    Q2[("Server-named queue 2<br/>exclusive, temporary")]
    C1["firstconsumer.py"]
    C2["secondconsumer.py"]

    P -->|"Publish (routing key ignored)"| E
    E -->|"Message copy"| Q1
    E -->|"Message copy"| Q2
    Q1 -->|"Consume"| C1
    Q2 -->|"Consume"| C2
```

### How it works

1. Each consumer declares the `pubsub` fanout exchange, creates its own **server-named, exclusive queue**, and binds that queue to the exchange.
2. The producer declares the same exchange and publishes a message with an empty routing key.
3. The exchange ignores the routing key and routes a copy of the message to **every queue bound at that time**.
4. Because the consumers use separate queues, **both consumers receive a copy** instead of competing for the same message.

Start both consumers before running the producer. Messages published before a queue is bound are not stored for that queue, so this example does not retain messages for offline subscribers.

### Files

| File | Purpose |
|------|---------|
| `producer.py` | Declares the `pubsub` fanout exchange and publishes one message. |
| `firstconsumer.py` | Declares the exchange and an exclusive queue, binds the queue, and consumes messages. |
| `secondconsumer.py` | Runs a second independent subscriber with its own exclusive queue. |

### Run

Run all commands from the **repository root**.

**Terminal 1 — first consumer:**

```bash
python 3-PUB-SUB/firstconsumer.py
```

**Terminal 2 — second consumer:**

```bash
python 3-PUB-SUB/secondconsumer.py
```

**Terminal 3 — publish:**

```bash
python 3-PUB-SUB/producer.py
```

### Expected output

**`producer.py`:**

```text
 [x] Sent Message 'Hello I want to broadcast this message to all subscribers'
```

**`firstconsumer.py`:**

```text
Starting Consuming
firstconsumer - received new message: b'Hello I want to broadcast this message to all subscribers'
```

**`secondconsumer.py`:**

```text
Starting Consuming
secondconsumer - received new message: b'Hello I want to broadcast this message to all subscribers'
```

### Key concepts

| Concept | Description |
|---------|-------------|
| Fanout exchange | Routes messages to all currently bound queues, ignoring the routing key. |
| Server-named queue | Passing `queue=''` asks RabbitMQ to generate a unique queue name. |
| Exclusive queue | Belongs to the declaring connection and is deleted when that connection closes, making it temporary. |
| Binding | Connects a queue to an exchange so matching messages can be routed to that queue. |

---

## 4-ROUTING — Direct exchange routing

**Files:** [`producer.py`](4-ROUTING/producer.py) · [`analyticsconsumer.py`](4-ROUTING/analyticsconsumer.py) · [`paymentsconsumer.py`](4-ROUTING/paymentsconsumer.py) · [`1-direct-exchange.png`](4-ROUTING/1-direct-exchange.png)

Demonstrates **selective message routing** with a RabbitMQ **direct exchange**. A producer publishes to the `routing` exchange, while analytics and payments consumers use separate queues and binding keys to select which messages they receive.

### High-level architecture

```mermaid
flowchart LR
    P["producer.py<br/>publishes one message"]
    X{"routing exchange<br/>direct"}
    QA[("Server-named exclusive queue<br/>analytics")]
    QP[("Server-named exclusive queue<br/>payments")]
    A["analyticsconsumer.py"]
    C["paymentsconsumer.py"]

    P -->|"publish: routing_key = both"| X
    X -->|"matching keys:<br/>analyticsonly or both"| QA
    X -->|"matching keys:<br/>paymentsonly or both"| QP
    QA -->|"consume"| A
    QP -->|"consume"| C
```

### Original concept sketch

![Direct exchange concept sketch](4-ROUTING/1-direct-exchange.png)

> The supplied sketch explains direct exchanges generally. Its `userpayments`, `userpurchases`, and Shop labels are conceptual examples; the executable code uses `analyticsonly`, `paymentsonly`, and `both`, with Analytics and Payments consumers.

### How direct routing works

A direct exchange compares a message's **routing key** with each queue's **binding key**. It routes a copy to every queue whose binding key is an exact match.

| Message routing key | Analytics queue bindings | Payments queue bindings | Receiving consumer(s) |
|---------------------|--------------------------|-------------------------|-----------------------|
| `analyticsonly` | Match | No match | Analytics only |
| `paymentsonly` | No match | Match | Payments only |
| `both` (current producer) | Match | Match | Analytics and Payments |
| Any other value | No match | No match | None; the message is unroutable |

### Run

**Terminal 1 — Analytics:**

```bash
python 4-ROUTING/analyticsconsumer.py
```

**Terminal 2 — Payments:**

```bash
python 4-ROUTING/paymentsconsumer.py
```

**Terminal 3 — Publish:**

```bash
python 4-ROUTING/producer.py
```

With the default `both` routing key, both consumers print the message.

### Try other routing keys

Change the `routing_key` argument in `4-ROUTING/producer.py`:

| Routing key | Expected result |
|-------------|-----------------|
| `analyticsonly` | Only Analytics prints the message. |
| `paymentsonly` | Only Payments prints the message. |
| `both` | Both consumers print the message. |
| `unknown` | Neither consumer prints the message. |

---

## 5-TOPICS — Topic exchange

**Files:** [`producer.py`](5-TOPICS/producer.py) · [`analyticsconsumer.py`](5-TOPICS/analyticsconsumer.py) · [`paymentsconsumer.py`](5-TOPICS/paymentsconsumer.py) · [`userconsumer.py`](5-TOPICS/userconsumer.py) · [`2-topic-exchange.png`](5-TOPICS/2-topic-exchange.png) · [`3-topic-exchange-hash.png`](5-TOPICS/3-topic-exchange-hash.png)

A minimal Python example of a RabbitMQ **topic exchange**. One producer publishes two messages, and three independent consumers use wildcard binding keys to receive all, some, or none of those messages.

### Architecture

All scripts connect to RabbitMQ at `localhost` and use the topic exchange `mytopicexchange`.

```mermaid
flowchart LR
    P["producer.py"]

    subgraph RabbitMQ["RabbitMQ on localhost"]
        X{"mytopicexchange<br/>type: topic"}
        QU[("Server-named exclusive queue<br/>binding: user.#")]
        QP[("Server-named exclusive queue<br/>binding: #.payments")]
        QA[("Server-named exclusive queue<br/>binding: *.europe.*")]
    end

    U["userconsumer.py<br/>User consumer"]
    Pay["paymentsconsumer.py<br/>Payments consumer"]
    A["analyticsconsumer.py<br/>Analytics consumer"]

    P -->|"user.europe.payments<br/>A european user paid for something"| X
    P -->|"business.europe.order<br/>A european business ordered goods"| X

    X -->|"matches user.#"| QU
    X -->|"matches #.payments"| QP
    X -->|"matches *.europe.*"| QA

    QU -->|"user.europe.payments"| U
    QP -->|"user.europe.payments"| Pay
    QA -->|"user.europe.payments<br/>business.europe.order"| A
```

### Topic routing rules

Routing keys and binding keys are sequences of words separated by dots, such as `user.europe.payments`.

| Pattern | Meaning | Example |
|---------|---------|---------|
| `*` | Matches **exactly one** word at that position. | `*.europe.*` matches `business.europe.order`, but not `europe.order`. |
| `#` | Matches **zero or more** words. | `#.payments` matches `payments`, `user.payments`, and `user.europe.payments`. |
| No wildcard | Matches that literal word. | `user.#` requires the first word to be `user`. |

| Consumer | Binding key | Selection rule |
|----------|-------------|----------------|
| Analytics | `*.europe.*` | Exactly three words; the second word must be `europe`. |
| Payments | `#.payments` | The final word must be `payments`; any number of words may precede it. |
| User | `user.#` | The first word must be `user`; any number of words may follow it. |

| Published routing key | `user.#` | `#.payments` | `*.europe.*` | Final delivery |
|-----------------------|:--------:|:------------:|:------------:|----------------|
| `user.europe.payments` | Match | Match | Match | User, Payments, and Analytics each receive a copy. |
| `business.europe.order` | No match | No match | Match | Only Analytics receives the message. |

### Run

Start all consumers **before** running the producer (four terminals):

```bash
# Terminal 1 — Analytics
python 5-TOPICS/analyticsconsumer.py

# Terminal 2 — Payments
python 5-TOPICS/paymentsconsumer.py

# Terminal 3 — User
python 5-TOPICS/userconsumer.py

# Terminal 4 — Producer
python 5-TOPICS/producer.py
```

### Expected consumer output

**Analytics:**

```text
Analytics Starting Consuming
Analytics - received new message: b'A european user paid for something'
Analytics - received new message: b'A european business ordered goods'
```

**Payments:**

```text
Payments Starting Consuming
Payments - received new message: b'A european user paid for something'
```

**User:**

```text
User Starting Consuming
User - received new message: b'A european user paid for something'
```

---

## 6-REQUEST-REPLY — Request/reply pattern

**Files:** [`server.py`](6-REQUEST-REPLY/server.py) · [`client.py`](6-REQUEST-REPLY/client.py)

Demonstrates the **request/reply (RPC)** pattern using RabbitMQ's default exchange together with `reply_to` and `correlation_id` message properties.

### How it works

The client publishes a request to the `request-queue` with a unique `correlation_id` and a `reply_to` address pointing at a temporary, exclusive callback queue. The server consumes from `request-queue`, processes the request, and publishes the reply back to the `reply_to` queue. The client matches replies to requests using the `correlation_id`.

| Component | Configuration |
|-----------|---------------|
| Exchange | Default exchange (direct, no name) |
| Request queue | Durable `request-queue` |
| Reply queue | Temporary, exclusive, server-named |
| Client properties | `reply_to` + `correlation_id` |
| Acknowledgement | `auto_ack=True` |

### Server (`server.py`)

1. Declares the durable `request-queue`.
2. Consumes requests with `auto_ack=True`.
3. On each request, prints the `correlation_id` and publishes a reply (`Hey its your reply to <id>`) to the `reply_to` queue named in the request's properties.

### Client (`client.py`)

1. Declares a temporary exclusive callback queue and starts consuming replies from it.
2. Declares the durable `request-queue`.
3. Publishes `Can I request a reply?` to `request-queue` with `reply_to` set to the callback queue and a unique `correlation_id` (UUID).
4. Prints each received reply.

### Run

```bash
# Terminal 1
python 6-REQUEST-REPLY/server.py

# Terminal 2
python 6-REQUEST-REPLY/client.py
```

Expected client output:

```text
Sending Request: <uuid>
Starting Client
reply recieved: b'Hey its your reply to <uuid>'
```

Expected server output:

```text
Starting Server
Received Request: <uuid>
```

---

## 7-OTHER-EXCHANGES — Headers, exchange-to-exchange, consistent-hash

**Files:** [`Headers-Exchange/`](7-OTHER-EXCHANGES/Headers-Exchange/) · [`Exchange-Exchange/`](7-OTHER-EXCHANGES/Exchange-Exchange/) · [`Consistant-Hashing-Exchange/`](7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/)

Three small Pika examples demonstrating headers-based routing, exchange-to-exchange routing, and consistent hashing. All scripts connect to RabbitMQ at `localhost`.

> The first two examples share the durable queue name `letterbox`, so run them one at a time to avoid competing consumers or stale bindings affecting the demo.

### 1. Headers exchange

**Files:** [`producer.py`](7-OTHER-EXCHANGES/Headers-Exchange/producer.py) · [`consumer.py`](7-OTHER-EXCHANGES/Headers-Exchange/consumer.py)

![Headers exchange concept](7-OTHER-EXCHANGES/1-The-Header-Exchange.png)

A **headers exchange** routes using message headers rather than the routing key.

| Component | Code configuration |
|-----------|--------------------|
| Exchange | `headersexchange`, type `headers` |
| Queue | Durable `letterbox` |
| Binding | `x-match: any`, `name: brian`, `age: 21` |
| Publication | Header `name: brian`; empty routing key |

**Workflow**

1. The consumer declares the exchange and queue, adds the binding, and starts consuming.
2. The producer declares the same exchange and publishes one message with the `name` header.
3. Because `x-match` is `any`, only one binding header must match. `name: brian` matches, so the message reaches `letterbox` even though the publication has no `age` header.
4. The consumer prints the message body as bytes.

```bash
# Terminal 1
python 7-OTHER-EXCHANGES/Headers-Exchange/consumer.py

# Terminal 2
python 7-OTHER-EXCHANGES/Headers-Exchange/producer.py
```

Expected consumer output:

```text
Starting Consuming
received new message: b'This message will be sent with headers'
```

### 2. Exchange-to-exchange routing

**Files:** [`producer.py`](7-OTHER-EXCHANGES/Exchange-Exchange/producer.py) · [`consumer.py`](7-OTHER-EXCHANGES/Exchange-Exchange/consumer.py)

![Exchange-to-exchange routing concept](7-OTHER-EXCHANGES/1-Exchange-To-Exchange-Routing.png)

An exchange can be bound to another exchange, allowing routing logic to be composed into multiple stages.

```text
producer.py → firstexchange (direct) → secondexchange (fanout)
            → letterbox queue → consumer.py
```

**Workflow**

1. The consumer declares `secondexchange` as `fanout`, declares durable queue `letterbox`, and binds the queue to it.
2. The producer declares `firstexchange` as `direct` and `secondexchange` as `fanout`, then binds `secondexchange` (destination) to `firstexchange` (source).
3. It publishes with an empty routing key to `firstexchange`. The empty-key exchange binding forwards the message to `secondexchange`.
4. The fanout exchange copies the message to every queue bound to it—in this code, `letterbox`—and the consumer prints it.

```bash
# Terminal 1
python 7-OTHER-EXCHANGES/Exchange-Exchange/consumer.py

# Terminal 2
python 7-OTHER-EXCHANGES/Exchange-Exchange/producer.py
```

Expected consumer output:

```text
Starting Consuming
received new message: b'This message has gone through multiple exchanges'
```

### 3. Consistent hashing exchange

**Files:** [`producer.py`](7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/producer.py) · [`consumer.py`](7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/consumer.py) · [`SetUp.md`](7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/SetUp.md)

![Consistent hashing exchange concept](7-OTHER-EXCHANGES/1-The-Consistent-Hashing.png)

The `x-consistent-hash` exchange hashes each message's routing key and selects a bound queue. It is useful for distributing related messages consistently across queues.

Enable the RabbitMQ plugin once inside the container:

```bash
docker exec rabbitmq rabbitmq-plugins enable rabbitmq_consistent_hash_exchange
```

| Component | Code configuration |
|-----------|--------------------|
| Exchange | `samplehashing`, type `x-consistent-hash` |
| Queues and weights | `letterbox1`: binding key `1`; `letterbox2`: binding key `4` |
| Publication | Routing key `hash me!` |

**Workflow**

1. The consumer declares the exchange and two durable queues, then binds them with weights `1` and `4`.
2. The producer declares the same exchange and publishes one message.
3. RabbitMQ hashes `hash me!` and routes the publication to **one** queue, not both. With unchanged bindings, repeatedly publishing the same key selects the same queue.
4. Across many evenly distributed keys, the `1:4` weights give `letterbox2` approximately four times as many messages as `letterbox1` (about 80% versus 20%).

```bash
# Terminal 1
python 7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/consumer.py

# Terminal 2
python 7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/producer.py
```

Exactly one of these consumer lines appears for each publication:

```text
queue 1 received new message: b'Hello hash the routing key and pass me on please!'
queue 2 received new message: b'Hello hash the routing key and pass me on please!'
```

---

## 8-Exchange-Options — Alternate, dead-letter, manual ack

**Files:** [`Alternate-Exchange/`](8-Exchange-Options/Alternate-Exchange/) · [`DeadLetter-Exchange/`](8-Exchange-Options/DeadLetter-Exchange/) · [`Accept-Reject-Messages/`](8-Exchange-Options/Accept-Reject-Messages/) · [`1-Alternate-Exchange.png`](8-Exchange-Options/1-Alternate-Exchange.png) · [`2-DL-Exchange.png`](8-Exchange-Options/2-DL-Exchange.png)

Three Pika examples demonstrating different ways to handle message delivery: an **alternate exchange** for unroutable publications, a **dead-letter exchange** for expired messages, and **consumer acknowledgements/rejection** for explicit delivery settlement.

### Common setup

RabbitMQ must be available at `localhost:5672`, and Pika must be installed. Run all commands from the **repository root**. Start the consumer before its producer, leave the consumer running, and press `Ctrl+C` to stop it.

> **Run the examples independently.** The alternate- and dead-letter examples reuse `mainexchange` and `mainexchangequeue` with incompatible declaration arguments. RabbitMQ does not allow an existing resource to be redeclared with different properties. Use a fresh broker/virtual host, or remove the old demo exchange and queues through the management UI before switching examples.

### 1. Alternate Exchange

**Files:** [`producer.py`](8-Exchange-Options/Alternate-Exchange/producer.py) · [`consumer.py`](8-Exchange-Options/Alternate-Exchange/consumer.py)

An **alternate exchange** receives a publication only when the original exchange cannot route it to any queue. It is a routing fallback, not a second copy of every successful delivery.

| Component | Configuration |
|-----------|---------------|
| Main exchange | `mainexchange`, type `direct`, with `alternate-exchange: altexchange` |
| Main queue | Durable `mainexchangequeue`, bound with key `test` |
| Alternate exchange | `altexchange`, type `fanout` |
| Alternate queue | Durable `altexchangequeue`, bound to `altexchange` |
| Default publication | Body `Hello this is my first message`, routing key `test` |

```mermaid
flowchart LR
    P["producer.py<br/>publish one message<br/>routing key: test"]

    subgraph BROKER["RabbitMQ on localhost"]
        direction LR
        MX["mainexchange<br/>direct<br/>alternate = altexchange"]
        MQ["mainexchangequeue<br/>durable; binding: test"]
        AX["altexchange<br/>fanout"]
        AQ["altexchangequeue<br/>durable"]

        MX -->|"key test matches"| MQ
        MX -.->|"no main binding matches"| AX
        AX -->|"fanout"| AQ
    end

    MC["Main callback<br/>consumer.py"]
    AC["Alternate callback<br/>consumer.py"]

    P -->|"basic_publish"| MX
    MQ -->|"default delivery"| MC
    AQ -->|"fallback delivery"| AC
```

**Run and observe**

```bash
# Terminal 1
python 8-Exchange-Options/Alternate-Exchange/consumer.py

# Terminal 2
python 8-Exchange-Options/Alternate-Exchange/producer.py
```

Default consumer output:

```text
Starting Consuming
Main - received new message: b'Hello this is my first message'
```

To exercise the fallback, change the producer's routing key to `unknown`. The direct exchange cannot route it, so RabbitMQ forwards it to `altexchange`, whose callback prints:

```text
Alt - received new message: b'Hello this is my first message'
```

### 2. Dead-Letter Exchange (TTL Expiry)

**Files:** [`producer.py`](8-Exchange-Options/DeadLetter-Exchange/producer.py) · [`consumer.py`](8-Exchange-Options/DeadLetter-Exchange/consumer.py)

A **dead-letter exchange (DLX)** is a normal exchange to which RabbitMQ republishes dead-lettered messages. This code demonstrates queue-level TTL expiry only.

| Component | Configuration |
|-----------|---------------|
| Main exchange | `mainexchange`, type `direct` |
| Source queue | Durable `mainexchangequeue`, bound with key `test` |
| Source-queue arguments | `x-message-ttl: 1000` ms and `x-dead-letter-exchange: dlx` |
| Dead-letter exchange | `dlx`, type `fanout` |
| Dead-letter queue | Durable `deadletterqueue`, bound to `dlx` |
| Publication | Body `This message might expire`, routing key `test` |

```mermaid
flowchart LR
    P["producer.py<br/>publish one message<br/>routing key: test"]

    subgraph BROKER["RabbitMQ on localhost"]
        direction LR
        MX["mainexchange<br/>direct"]
        MQ["mainexchangequeue<br/>durable; binding: test<br/>TTL: 1000 ms<br/>DLX: dlx"]
        DX["dlx<br/>fanout"]
        DQ["deadletterqueue<br/>durable"]

        MX -->|"key test matches"| MQ
        MQ -->|"TTL expires<br/>original key retained"| DX
        DX -->|"fanout"| DQ
    end

    C["Dead-letter callback<br/>consumer.py"]
    ACK["basic_ack<br/>single delivery"]

    P -->|"basic_publish"| MX
    DQ -->|"dead-letter delivery"| C
    C --> ACK
```

**Run and observe**

```bash
# Terminal 1
python 8-Exchange-Options/DeadLetter-Exchange/consumer.py

# Terminal 2
python 8-Exchange-Options/DeadLetter-Exchange/producer.py
```

After the TTL has elapsed:

```text
Starting Consuming
Dead letter - received new message: b'This message might expire'
```

### 3. Accept, Acknowledge, and Reject Messages

**Files:** [`producer.py`](8-Exchange-Options/Accept-Reject-Messages/producer.py) · [`consumer.py`](8-Exchange-Options/Accept-Reject-Messages/consumer.py)

With manual acknowledgements, RabbitMQ waits for the consumer to settle each delivery. A positive acknowledgement (`basic_ack`) confirms successful processing; `basic_nack` or `basic_reject` can reject one or more deliveries.

| Component | Configuration |
|-----------|---------------|
| Exchange | `acceptrejectexchange`, type `fanout` |
| Queue | Durable `letterbox`, bound with `samplekey` |
| Publication loop | Publishes `Lets send this`, waits for `input()` before the next message |
| Settlement | Manual (`auto_ack=False`); active code attempts cumulative `basic_ack` every fifth delivery |

**Run**

```bash
# Terminal 1
python 8-Exchange-Options/Accept-Reject-Messages/consumer.py

# Terminal 2
python 8-Exchange-Options/Accept-Reject-Messages/producer.py
```

> **Known issue in the supplied code:** the active `basic_ack` call passes `requeue=False`, but Pika's `basic_ack` accepts only `delivery_tag` and `multiple`. On the fifth delivery Pika raises `TypeError: ... got an unexpected keyword argument 'requeue'`. Remove the unsupported `requeue=False` argument (`ch.basic_ack(delivery_tag=method.delivery_tag, multiple=True)`) to achieve the intended cumulative acknowledgement.

---

## 9-Celery-with-RabbitMQ — Celery task queues end-to-end

**Files:** [`src/celery_app/`](9-Celery-with-RabbitMQ/src/celery_app/) · [`scripts/`](9-Celery-with-RabbitMQ/scripts/) · [`tests/`](9-Celery-with-RabbitMQ/tests/) · [`deploy/`](9-Celery-with-RabbitMQ/deploy/) · [chapter README](9-Celery-with-RabbitMQ/README.md) · [PLANS.md](9-Celery-with-RabbitMQ/PLANS.md)

The largest module and the only one with a test suite. Unlike modules 1–8
(raw Pika against a single broker), module 9 wires **Celery 5.7** on top of
RabbitMQ with **Redis** as the result backend — the design in one sentence is
*RabbitMQ carries work, Redis carries state*. It implements Chapter 5 of the
book (see [Sources](#sources)), including 17 verified errata corrections where
the book's snippets are outdated.

### What it covers

| Area | Highlights |
|------|-----------|
| Task design | Modular catalogue (`system`, `math`, `io`, `data`, `priority`, `workflows`, `periodic`) with idempotency keys in Redis |
| Routing & priority | Four worker lanes, per-lane concurrency/prefetch/pool, `x-max-priority` bounded priorities |
| Reliability | Late acks, retry with backoff + jitter, `expires=` handling, dead-letter exchange and replay script |
| Results | Redis-backed tracking: `STARTED` state, progress updates, groups and chord fan-in callbacks |
| Scheduling | Celery Beat intervals and crontab jobs, idempotent per-slot execution |
| Security | Fernet payload encryption, SSRF allow-list, TLS/mTLS support, hardened vhost/user setup |
| Observability | Structured logs, queue-depth checker, Flower support, Docker worker image |

### Worker lanes

One process per lane; the shell scripts read this table from
`python -m celery_app.lanes` so code and tooling cannot drift.

| Lane | Queues (`-Q`) | Concurrency | Prefetch | Pool |
|------|---------------|-------------|----------|------|
| `high` | `high_priority` | 5 | 1 | prefork |
| `default_io` | `default,io` | 4 | 2 | prefork |
| `cpu` | `cpu` | 2 | 1 | prefork |
| `low` | `low_priority` | 2 | 2 | prefork |

### Run

Commands below run **inside `9-Celery-with-RabbitMQ/`**, not from the repository root. A Docker-based RabbitMQ + Redis stack replaces the standalone broker used by modules 1–8.

```bash
cd 9-Celery-with-RabbitMQ
python -m pip install -r requirements.txt   # celery 5.7, redis, flower, cryptography, pika
docker compose up -d                        # rabbitmq:4-management (5672/15672) + redis:7-alpine (6379)
./scripts/start_workers.sh &                # start all four lanes
./scripts/verify_setup.sh                   # exits 0 when broker → queue → worker → result round-trips

python scripts/run_task.py --task celery_app.tasks.system.ping --wait
python scripts/run_task.py --task celery_app.tasks.math.add --args '[4, 4]' --wait

./scripts/run_e2e.sh --tier full            # lanes, Beat, pytest suite, teardown
```

Offline unit tests need no broker, Redis, or worker at all:

```bash
python -m pytest -q -m unit                 # 68 offline tests
```

### Where to read more

| Document | Contents |
|----------|----------|
| [`9-Celery-with-RabbitMQ/README.md`](9-Celery-with-RabbitMQ/README.md) | Full architecture, environment configuration, task catalogue, chapter→code map, errata, troubleshooting |
| [`9-Celery-with-RabbitMQ/PLANS.md`](9-Celery-with-RabbitMQ/PLANS.md) | Test-first implementation plan, verification evidence, audit ledger |
| [`Chapter 5 source`](<9-Celery-with-RabbitMQ/Chapter 5 - Managing Asynchronous Tasks with Celery.md>) | Converted Markdown of the book chapter being implemented |

---

## Diagrams index

| # | Diagram | Location |
|---|---------|----------|
| 4 | Direct exchange concept sketch | [`4-ROUTING/1-direct-exchange.png`](4-ROUTING/1-direct-exchange.png) |
| 5 | Topic exchange | [`5-TOPICS/2-topic-exchange.png`](5-TOPICS/2-topic-exchange.png) |
| 5 | Topic exchange hash | [`5-TOPICS/3-topic-exchange-hash.png`](5-TOPICS/3-topic-exchange-hash.png) |
| 7 | Headers exchange concept | [`7-OTHER-EXCHANGES/1-The-Header-Exchange.png`](7-OTHER-EXCHANGES/1-The-Header-Exchange.png) |
| 7 | Exchange-to-exchange routing | [`7-OTHER-EXCHANGES/1-Exchange-To-Exchange-Routing.png`](7-OTHER-EXCHANGES/1-Exchange-To-Exchange-Routing.png) |
| 7 | Consistent hashing concept | [`7-OTHER-EXCHANGES/1-The-Consistent-Hashing.png`](7-OTHER-EXCHANGES/1-The-Consistent-Hashing.png) |
| 8 | Alternate exchange | [`8-Exchange-Options/1-Alternate-Exchange.png`](8-Exchange-Options/1-Alternate-Exchange.png) |
| 8 | Dead-letter exchange | [`8-Exchange-Options/2-DL-Exchange.png`](8-Exchange-Options/2-DL-Exchange.png) |

Mermaid flowcharts are embedded inline throughout this document (sections 3, 4, 5, and 8).

---

## Commands reference

This section consolidates every command needed to run the examples across all nine chapters, from starting RabbitMQ to executing each producer/consumer pair. Run all commands from the **repository root** unless noted otherwise.

### Start RabbitMQ with Docker

In order to run any of the examples, a RabbitMQ broker must be reachable at `localhost:5672`. The quickest way is to start the official RabbitMQ management image with Docker. The container exposes the AMQP port `5672` for the clients and the management UI port `15672` for inspecting exchanges, queues, and bindings.

```bash
docker run -d --hostname my-rabbit --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If a container named `rabbitmq` already exists but is stopped, start it again instead of creating a new one:

```bash
docker start rabbitmq
```

The management UI is then available at <http://localhost:15672> using the default credentials `guest` / `guest`.

### Install the Python client

All examples use Pika, the RabbitMQ Python client. Install it into the Python environment used by the `python` commands below:

```bash
python -m pip install pika
```

### Chapter 1 — First producer/consumer app

Directory: `1-FIRST-RABBITMQ-APP/`

This is the simplest example: one producer publishes a single message to the durable `letterbox` queue via the default (unnamed) exchange, and one consumer receives it.

Start the consumer first so the queue exists before the message is published:

```bash
# Terminal 1 — start the consumer
python 1-FIRST-RABBITMQ-APP/consumer.py
```

Then publish the message from a second terminal:

```bash
# Terminal 2 — send one message
python 1-FIRST-RABBITMQ-APP/producer.py
```

### Chapter 2 — Competing consumers

Directory: `2-COMPETING-CONSUMERS/`

This example demonstrates the competing-consumers pattern: multiple workers share one durable queue, and each message is processed by exactly one consumer. The producer publishes messages in a loop until interrupted.

Start one or more consumers (each runs until you press `Ctrl+C`):

```bash
# Terminal 1 — first worker
python 2-COMPETING-CONSUMERS/consumer.py

# Terminal 2 — optional second worker
python 2-COMPETING-CONSUMERS/consumer.py
```

Then run the producer to stream messages:

```bash
# Terminal 3 — publish messages continuously
python 2-COMPETING-CONSUMERS/producer.py
```

With two workers running, observe that each message is processed by only one of them.

### Chapter 3 — Publish/subscribe (fanout exchange)

Directory: `3-PUB-SUB/`

This example broadcasts one message to every bound queue using a fanout exchange. Both consumers must be running before the producer publishes, because messages published before a queue is bound are not stored for offline subscribers.

Start both consumers in separate terminals:

```bash
# Terminal 1 — first subscriber
python 3-PUB-SUB/firstconsumer.py

# Terminal 2 — second subscriber
python 3-PUB-SUB/secondconsumer.py
```

Then publish one broadcast message:

```bash
# Terminal 3 — publish once
python 3-PUB-SUB/producer.py
```

Run the producer again whenever you want to broadcast another message. Press `Ctrl+C` in each consumer terminal to stop consuming.

### Chapter 4 — Direct exchange routing

Directory: `4-ROUTING/`

This example routes messages selectively using a direct exchange with exact routing-key / binding-key matches. Start both consumers before publishing so both can receive messages bound with the `both` routing key.

Start the Analytics consumer:

```bash
# Terminal 1 — analytics consumer
python 4-ROUTING/analyticsconsumer.py
```

Start the Payments consumer:

```bash
# Terminal 2 — payments consumer
python 4-ROUTING/paymentsconsumer.py
```

Then publish one message (default routing key `both`):

```bash
# Terminal 3 — publish
python 4-ROUTING/producer.py
```

To experiment with selective delivery, edit `routing_key` in `4-ROUTING/producer.py` (for example to `analyticsonly`, `paymentsonly`, or `unknown`), save the file, and run the producer again while the consumers remain running.

### Chapter 5 — Topic exchange

Directory: `5-TOPICS/`

This example demonstrates pattern-based routing with the `*` (one word) and `#` (zero or more words) wildcards. Start all three consumers before running the producer.

Start all consumers (four terminals total):

```bash
# Terminal 1 — Analytics (binding: *.europe.*)
python 5-TOPICS/analyticsconsumer.py

# Terminal 2 — Payments (binding: #.payments)
python 5-TOPICS/paymentsconsumer.py

# Terminal 3 — User (binding: user.#)
python 5-TOPICS/userconsumer.py
```

Then run the producer, which publishes two messages:

```bash
# Terminal 4 — producer
python 5-TOPICS/producer.py
```

The producer prints both sent messages and exits; the consumers continue running until you press `Ctrl+C`.

### Chapter 6 — Request/reply pattern

Directory: `6-REQUEST-REPLY/`

This example demonstrates RPC-style request/reply using the default exchange, a durable request queue, and a temporary exclusive callback queue with `reply_to` and `correlation_id` properties.

Start the server first:

```bash
# Terminal 1 — server
python 6-REQUEST-REPLY/server.py
```

Then run the client, which sends one request and waits for the reply:

```bash
# Terminal 2 — client
python 6-REQUEST-REPLY/client.py
```

### Chapter 7 — Other exchange patterns

Directory: `7-OTHER-EXCHANGES/`

This chapter contains three independent examples: headers exchange, exchange-to-exchange routing, and consistent hashing. Run each pair one at a time, because the first two share the durable queue name `letterbox`.

#### 7.1 Headers exchange

Start the consumer:

```bash
# Terminal 1
python 7-OTHER-EXCHANGES/Headers-Exchange/consumer.py
```

Then publish:

```bash
# Terminal 2
python 7-OTHER-EXCHANGES/Headers-Exchange/producer.py
```

#### 7.2 Exchange-to-exchange routing

Start the consumer:

```bash
# Terminal 1
python 7-OTHER-EXCHANGES/Exchange-Exchange/consumer.py
```

Then publish:

```bash
# Terminal 2
python 7-OTHER-EXCHANGES/Exchange-Exchange/producer.py
```

#### 7.3 Consistent hashing exchange

This example requires the `rabbitmq_consistent_hash_exchange` plugin to be enabled inside the RabbitMQ container. Enable it once:

```bash
docker exec rabbitmq rabbitmq-plugins enable rabbitmq_consistent_hash_exchange
```

Then start the consumer:

```bash
# Terminal 1
python 7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/consumer.py
```

And publish:

```bash
# Terminal 2
python 7-OTHER-EXCHANGES/Consistant-Hashing-Exchange/producer.py
```

### Chapter 8 — Exchange options

Directory: `8-Exchange-Options/`

This chapter contains three independent examples: alternate exchange, dead-letter exchange, and manual acknowledgement/rejection. The alternate- and dead-letter examples reuse `mainexchange` and `mainexchangequeue` with incompatible declaration arguments, so run them against a fresh broker (or delete the old demo resources through the management UI) before switching examples.

#### 8.1 Alternate exchange

Start the consumer:

```bash
# Terminal 1
python 8-Exchange-Options/Alternate-Exchange/consumer.py
```

Then publish with the default routing key `test`:

```bash
# Terminal 2
python 8-Exchange-Options/Alternate-Exchange/producer.py
```

To exercise the fallback path, temporarily change the producer's routing key to `unknown` and run the producer again.

#### 8.2 Dead-letter exchange (TTL expiry)

Start the consumer:

```bash
# Terminal 1
python 8-Exchange-Options/DeadLetter-Exchange/consumer.py
```

Then publish one message:

```bash
# Terminal 2
python 8-Exchange-Options/DeadLetter-Exchange/producer.py
```

Wait for the message's 1000 ms queue TTL to expire; the dead-letter callback will then print the message.

#### 8.3 Accept, acknowledge, and reject messages

Start the consumer:

```bash
# Terminal 1
python 8-Exchange-Options/Accept-Reject-Messages/consumer.py
```

Then run the producer, which publishes one message per iteration and waits for you to press Enter before the next:

```bash
# Terminal 2 — publishes in a loop, press Enter between messages
python 8-Exchange-Options/Accept-Reject-Messages/producer.py
```

Press `Ctrl+C` in each consumer terminal to stop consuming when finished.

### Chapter 9 — Celery with RabbitMQ

Directory: `9-Celery-with-RabbitMQ/`

This chapter is self-contained: it brings up its own RabbitMQ + Redis stack with Docker Compose (no separate broker install or standalone Pika clients needed) and runs everything through helper scripts. Unlike the other chapters, run these commands from **inside the chapter directory**:

```bash
cd 9-Celery-with-RabbitMQ

# 1. Broker (RabbitMQ 4.x on 5672/15672) + result backend (Redis 7 on 6379)
docker compose up -d
docker compose ps

# 2. Python dependencies for the Celery app
python -m pip install -r requirements.txt

# 3. Start the four worker lanes and verify the full round-trip
./scripts/start_workers.sh &
./scripts/verify_setup.sh

# 4. Publish and wait for task results
python scripts/run_task.py --task celery_app.tasks.system.ping --wait

# 5. Offline unit tests (no broker, no Redis, no worker)
python -m pytest -q -m unit

# 6. Full end-to-end suite (integration + e2e + slow tiers)
./scripts/run_e2e.sh --tier full
```

---

## License / notes

All examples are intended for local learning and routing demonstrations, not production reliability. They use `auto_ack=True` by default (except where noted), non-persistent messages, no publisher confirms, and temporary/exclusive queues that disappear when their consumer disconnects.

---

## Acknowledgements

Sincere thanks to the two sources this project stands on (see [Sources](#sources)):

- 📖 **Walter Oliveira**, author of the book *Python with RabbitMQ: Scalable messaging with Python* (2025). His Chapter 5 — "Managing Asynchronous Tasks with Celery" — is the blueprint for module 9; where his snippets needed corrections for current Celery/RabbitMQ versions, the [errata in the chapter README](9-Celery-with-RabbitMQ/README.md#chapter-errata-applied-here) documents them.
- ▶️ **Brian Delaney ([jumpstartCS](https://www.youtube.com/@jumpstartcs))**, for the free RabbitMQ tutorial series and its [companion code repository](https://github.com/delaneybrian/jumpstartCS-rabbitmq-python) — the foundation for modules 1–8 in this repository.