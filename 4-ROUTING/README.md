# 4-ROUTING — RabbitMQ Direct Exchange Routing

This example demonstrates **selective message routing** with a RabbitMQ **direct exchange**. A producer publishes to the `routing` exchange, while analytics and payments consumers use separate queues and binding keys to select which messages they receive.

With the code as supplied, the producer publishes one message using the routing key `both`. Both queues have a binding for that key, so **both consumers receive a copy of the message**.

---

## Table of contents

- [High-level architecture](#high-level-architecture)
- [Project files](#project-files)
- [How direct routing works](#how-direct-routing-works)
- [Code walkthrough](#code-walkthrough)
- [Prerequisites](#prerequisites)
- [Run the project](#run-the-project)
- [Expected output](#expected-output)
- [Try other routing keys](#try-other-routing-keys)
- [Inspect RabbitMQ](#inspect-rabbitmq)
- [Troubleshooting](#troubleshooting)
- [Demo limitations](#demo-limitations)

---

## High-level architecture

The diagram below reflects the names and routing keys used by the Python files:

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

Text-based fallback:

```text
                                      analyticsonly ─┐
                                                     ├─> analytics queue ─> analyticsconsumer.py
producer.py ── publish to routing direct exchange ───┤        both ────────┘
             (default routing key: both)             │
                                      paymentsonly ──┐
                                                     ├─> payments queue ───> paymentsconsumer.py
                                                          both ────────────┘
```

### Original concept sketch

![Direct exchange concept sketch](1-direct-exchange.png)

> The supplied sketch explains direct exchanges generally. Its `userpayments`, `userpurchases`, and Shop labels are conceptual examples; the executable code uses `analyticsonly`, `paymentsonly`, and `both`, with Analytics and Payments consumers.

---

## Project files

| File | Purpose |
|------|---------|
| [`producer.py`](producer.py) | Declares the direct exchange, publishes one message with routing key `both`, prints the sent message, and closes its connection. |
| [`analyticsconsumer.py`](analyticsconsumer.py) | Creates an exclusive server-named queue, binds it with `analyticsonly` and `both`, and consumes messages continuously. |
| [`paymentsconsumer.py`](paymentsconsumer.py) | Creates an exclusive server-named queue, binds it with `paymentsonly` and `both`, and consumes messages continuously. |
| [`1-direct-exchange.png`](1-direct-exchange.png) | Hand-drawn reference diagram for the direct-exchange concept. |
| `README.md` | Setup, execution, routing behavior, and troubleshooting guide. |

---

## How direct routing works

A direct exchange compares a message's **routing key** with each queue's **binding key**. It routes a copy to every queue whose binding key is an exact match.

| Message routing key | Analytics queue bindings | Payments queue bindings | Receiving consumer(s) |
|---------------------|--------------------------|-------------------------|-----------------------|
| `analyticsonly` | Match | No match | Analytics only |
| `paymentsonly` | No match | Match | Payments only |
| `both` (current producer) | Match | Match | Analytics and Payments |
| Any other value | No match | No match | None; the message is unroutable |

Important details:

- `both` has no special meaning to RabbitMQ. It is simply a string bound to both queues in this example.
- Direct-exchange matching is exact; `payment*` does not act as a wildcard. Pattern-based routing belongs to the topic-exchange example.
- Each consumer owns a different queue. A message routed to both queues is copied, so the consumers do not compete for that message.
- Queues must exist and be bound **before** publication. This example does not save messages for consumers that start later.
- If no binding matches, RabbitMQ drops the message from the application's perspective. The producer does not request returned messages or publisher confirmations, so it reports only that it sent the message.

---

## Code walkthrough

### 1. Producer

[`producer.py`](producer.py) performs these steps:

1. Connects to RabbitMQ at `localhost` using Pika's default AMQP port, virtual host, and credentials.
2. Opens a channel and declares the `routing` exchange with type `direct`.
3. Creates the body `This message needs to be routed`.
4. Publishes it to `routing` with `routing_key='both'`.
5. Prints the sent message and closes the connection.

Declaring the same exchange in every script makes each script self-contained. Repeated declarations are valid when the exchange name and settings match.

### 2. Analytics consumer

[`analyticsconsumer.py`](analyticsconsumer.py) declares the same exchange and calls `queue_declare(queue='', exclusive=True)`:

- `queue=''` asks RabbitMQ to generate a unique queue name.
- `exclusive=True` ties the queue to this connection; it is deleted when that connection closes.

The queue is bound to `routing` twice, once with `analyticsonly` and once with `both`. `start_consuming()` then blocks while Pika invokes `on_message_received` for each delivery.

### 3. Payments consumer

[`paymentsconsumer.py`](paymentsconsumer.py) follows the same lifecycle but binds its own queue with `paymentsonly` and `both`.

Both consumers use `auto_ack=True`, so RabbitMQ considers a message acknowledged when it is delivered rather than after callback processing finishes. The callbacks print the raw body, which is why the output contains a Python bytes representation such as `b'...'`.

---

## Prerequisites

- **Python 3.13 or newer**, matching the repository's [`.python-version`](../.python-version) and [`pyproject.toml`](../pyproject.toml).
- **[Pika](https://pika.readthedocs.io/)**, the Python AMQP client imported by all three scripts.
- **RabbitMQ** reachable at `localhost:5672`.
- **Docker** for the setup below, or an equivalent local RabbitMQ installation.
- Optionally **[uv](https://docs.astral.sh/uv/)** for Python package installation.

The scripts use Pika's defaults: port `5672`, virtual host `/`, and username/password `guest` / `guest`. There are currently no command-line arguments or environment-variable settings for changing these values.

---

## Run the project

Run all application commands from the **repository root**, not from inside `4-ROUTING/`.

### 1. Start RabbitMQ

```bash
docker run -d --hostname my-rabbit --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If a container named `rabbitmq` already exists, start it instead:

```bash
docker start rabbitmq
```

The management UI will be available at <http://localhost:15672> with the default `guest` / `guest` credentials. For alternative setups and Docker-specific help, see the repository's [RabbitMQ installation guide](../install-rabbitmq-macos-docker.md).

### 2. Install Pika

Using `uv`:

```bash
uv pip install pika
```

Or using the Python interpreter's `pip`:

```bash
python -m pip install pika
```

Install Pika into the same environment used by the `python` commands below. The root `pyproject.toml` currently has an empty dependency list, so installing Pika explicitly is necessary.

### 3. Start the consumers

Open two terminals and leave both processes running.

**Terminal 1 — Analytics:**

```bash
python 4-ROUTING/analyticsconsumer.py
```

Wait for `Analytics Starting Consuming`, which indicates that its queue and bindings are ready.

**Terminal 2 — Payments:**

```bash
python 4-ROUTING/paymentsconsumer.py
```

Wait for `Payments Starting Consuming`. The consumers can be started in either order, but both should be ready before publishing if you want both to receive the default message.

### 4. Publish the message

Open a third terminal:

```bash
python 4-ROUTING/producer.py
```

The producer sends one message and exits. Run it again to publish another message. Press `Ctrl+C` in each consumer terminal when finished; closing a consumer connection also removes its exclusive queue.

---

## Expected output

**Analytics terminal:**

```text
Analytics Starting Consuming
Analytics - received new message: b'This message needs to be routed'
```

**Payments terminal:**

```text
Payments Starting Consuming
Payments - received new message: b'This message needs to be routed'
```

**Producer terminal:**

```text
sent message: This message needs to be routed
```

The two consumers run independently, so their output order is not guaranteed. With the default `both` routing key, each should print one received message for every producer run.

---

## Try other routing keys

To explore selective delivery, change the `routing_key` argument in [`producer.py`](producer.py), save the file, and run the producer again while the consumers remain running:

```python
channel.basic_publish(
    exchange='routing',
    routing_key='analyticsonly',
    body=message,
)
```

Use each value below to observe a different result:

| Routing key in `producer.py` | Expected result |
|------------------------------|-----------------|
| `analyticsonly` | Only Analytics prints the message. |
| `paymentsonly` | Only Payments prints the message. |
| `both` | Both consumers print the message. |
| `unknown` | Neither consumer prints the message because no queue binding matches. |

Only the publication routing key needs to change for these experiments. Do not change the queue binding keys unless you also want to change the routing rules.

---

## Inspect RabbitMQ

While both consumers are running, open the management UI at <http://localhost:15672>:

1. In **Exchanges**, find `routing` and confirm its type is `direct`.
2. In **Queues and Streams**, find the two generated queue names, typically beginning with `amq.gen-`.
3. Open each queue to inspect its two bindings:
   - Analytics: `analyticsonly` and `both`.
   - Payments: `paymentsonly` and `both`.
4. Publish again and observe the queues' message statistics.

The generated queues disappear after their consumer connections close. There may also be queues from other examples if you are using the same RabbitMQ container.

---
