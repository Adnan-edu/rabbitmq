# 3-PUB-SUB — RabbitMQ Publish/Subscribe (Fanout Exchange)

Demonstrates the **publish/subscribe pattern** using a RabbitMQ **fanout exchange**. A fanout exchange broadcasts every message it receives to **all queues bound to it**, ignoring the routing key.

---

## Table of contents

- [Overview](#overview)
- [Workflow diagram](#workflow-diagram)
- [Files](#files)
- [Prerequisites](#prerequisites)
- [Run the app](#run-the-app)
- [Expected output](#expected-output)
- [Key concepts](#key-concepts)

---

## Overview

1. Each consumer declares the `pubsub` fanout exchange, creates its own **server-named, exclusive queue**, and binds that queue to the exchange.
2. The producer declares the same exchange and publishes a message with an empty routing key.
3. The exchange ignores the routing key and routes a copy of the message to **every queue bound at that time**.
4. Because the consumers use separate queues, **both consumers receive a copy** instead of competing for the same message.

Start both consumers before running the producer. Messages published before a queue is bound are not stored for that queue, so this example does not retain messages for offline subscribers.

This pattern is useful for broadcasting the same event to independent subscribers, such as notifications, logging, and analytics.

---

## Workflow diagram

### Mermaid diagram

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

### Text-based fallback

```text
producer.py
    |
    | publish (routing key ignored)
    v
pubsub exchange (fanout)
    |
    +--> server-named queue 1 (exclusive, temporary)
    |         |
    |         v
    |         firstconsumer.py (receives a copy)
    |
    +--> server-named queue 2 (exclusive, temporary)
              |
              v
              secondconsumer.py (receives a copy)
```

---

## Files

| File | Purpose |
|------|---------|
| `producer.py` | Declares the `pubsub` fanout exchange and publishes one message. |
| `firstconsumer.py` | Declares the exchange and an exclusive queue, binds the queue, and consumes messages. |
| `secondconsumer.py` | Runs a second independent subscriber with its own exclusive queue. |
| `README.md` | This guide. |

---

## Prerequisites

- Python 3.13 or newer (see the root [`.python-version`](../.python-version)).
- [uv](https://docs.astral.sh/uv/) for installing the Python dependency.
- [Pika](https://pika.readthedocs.io/), the RabbitMQ Python client.
- Docker, or another RabbitMQ server reachable at `localhost:5672`.

---

## Run the app

Run all application commands below from the **repository root**.

### 1. Start RabbitMQ

```bash
docker run -d --hostname my-rabbit --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If a container named `rabbitmq` already exists, run `docker start rabbitmq` instead. The management UI is available at <http://localhost:15672>; the container created above uses the default `guest` / `guest` credentials.

For more setup and troubleshooting details, see the [RabbitMQ Docker guide](../install-rabbitmq-macos-docker.md).

### 2. Install the dependency

```bash
uv pip install pika
```

### 3. Start both consumers

Open two separate terminals.

**Terminal 1:**

```bash
python 3-PUB-SUB/firstconsumer.py
```

**Terminal 2:**

```bash
python 3-PUB-SUB/secondconsumer.py
```

Leave both consumers running. Each prints `Starting Consuming` after its queue is ready.

### 4. Publish a message

Open a third terminal and run:

```bash
python 3-PUB-SUB/producer.py
```

The producer sends one message and exits. Run it again whenever you want to broadcast another message. Press `Ctrl+C` in each consumer terminal to stop consuming.

---

## Expected output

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

Both consumers receive a copy of the same published message because each consumes from a different bound queue.

---

## Key concepts

| Concept | Description |
|---------|-------------|
| **Fanout exchange** | Routes messages to all currently bound queues, ignoring the routing key. |
| **Server-named queue** | Passing `queue=''` asks RabbitMQ to generate a unique queue name. |
| **Exclusive queue** | Belongs to the declaring connection and is deleted when that connection closes, making it temporary. |
| **Binding** | Connects a queue to an exchange so matching messages can be routed to that queue. |
| **Publish/subscribe** | Subscribers use separate queues and each receives a copy; subscribers sharing one queue would instead compete for messages. |

