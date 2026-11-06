# RabbitMQ Topic Exchange

A minimal Python example of a RabbitMQ **topic exchange**. One producer publishes two messages, and three independent consumers use wildcard binding keys to receive all, some, or none of those messages.

The project demonstrates:

- Publishing to a named topic exchange instead of directly to a queue.
- Matching routing keys with the `*` and `#` wildcards.
- Delivering one published message to multiple queues when several bindings match.
- Using server-named, exclusive, auto-deleted queues for independent consumers.

## Project contents

| File | Purpose |
| --- | --- |
| [`producer.py`](producer.py) | Declares the topic exchange and publishes two messages. |
| [`analyticsconsumer.py`](analyticsconsumer.py) | Consumes three-word routing keys whose middle word is `europe`. |
| [`paymentsconsumer.py`](paymentsconsumer.py) | Consumes routing keys ending in `payments`. |
| [`userconsumer.py`](userconsumer.py) | Consumes routing keys beginning with `user`. |

Their example messages and bindings differ from the Python scripts; the routing tables and diagrams below describe the **actual code**.

## Architecture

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
    X -.->|"hypothetical unmatched key:<br/>no binding matches; discard"| Dropped["No queue<br/>message is dropped"]

    QU -->|"user.europe.payments"| U
    QP -->|"user.europe.payments"| Pay
    QA -->|"user.europe.payments<br/>business.europe.order"| A

    classDef broker fill:#fff4df,stroke:#b7791f,color:#2d3748;
    classDef consumer fill:#eaf4ff,stroke:#3182ce,color:#2d3748;
    classDef dropped fill:#fff0f0,stroke:#c53030,color:#2d3748;
    class X,QU,QP,QA broker;
    class U,Pay,A consumer;
    class Dropped dropped;
```

Each consumer declares its own queue. Consequently, a message routed to multiple matching queues is delivered once to **each** queue, not divided among the three consumers.

## End-to-end lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant Terminal as Consumer terminals
    participant Consumer as Each consumer script
    participant Rabbit as RabbitMQ
    participant Producer as producer.py

    Terminal->>Consumer: Start analytics, payments, and user scripts
    Consumer->>Rabbit: Connect to localhost and open a channel
    Consumer->>Rabbit: Declare mytopicexchange as topic
    Consumer->>Rabbit: Declare an unnamed exclusive queue
    Rabbit-->>Consumer: Return a generated queue name
    Consumer->>Rabbit: Bind queue with its wildcard binding key
    Consumer->>Rabbit: basic_consume(auto_ack=True)
    Consumer->>Rabbit: start_consuming()

    Producer->>Rabbit: Connect and declare the same topic exchange
    Producer->>Rabbit: Publish user.europe.payments
    Rabbit->>Rabbit: Route to user.#, #.payments, and *.europe.* queues
    Rabbit-->>Consumer: Deliver the message to all three consumers
    Consumer-->>Terminal: Print the bytes representation of the body

    Producer->>Rabbit: Publish business.europe.order
    Rabbit->>Rabbit: Route only to the *.europe.* queue
    Rabbit-->>Consumer: Deliver only to the analytics consumer
    Consumer-->>Terminal: Print the bytes representation of the body

    Producer->>Rabbit: Close the connection
    Note over Consumer,Rabbit: Consumers remain blocked in start_consuming()<br/>until interrupted with Ctrl+C.
    Consumer->>Rabbit: Connection closes after Ctrl+C
    Rabbit->>Rabbit: Delete that consumer's exclusive queue
```

## Topic routing rules

Routing keys and binding keys are sequences of words separated by dots, such as `user.europe.payments`.

| Pattern | Meaning | Example |
| --- | --- | --- |
| `*` | Matches **exactly one** word at that position. | `*.europe.*` matches `business.europe.order`, but not `europe.order`. |
| `#` | Matches **zero or more** words. | `#.payments` matches `payments`, `user.payments`, and `user.europe.payments`. |
| No wildcard | Matches that literal word. | `user.#` requires the first word to be `user`. |

RabbitMQ evaluates every queue binding independently. A message can therefore be routed to zero, one, or several queues.

### Bindings implemented by this project

| Consumer | Binding key | Selection rule |
| --- | --- | --- |
| Analytics | `*.europe.*` | Exactly three words; the second word must be `europe`. |
| Payments | `#.payments` | The final word must be `payments`; any number of words may precede it. |
| User | `user.#` | The first word must be `user`; any number of words may follow it. |

### Results for the two published messages

| Published routing key | `user.#` | `#.payments` | `*.europe.*` | Final delivery |
| --- | :---: | :---: | :---: | --- |
| `user.europe.payments` | Match | Match | Match | User, Payments, and Analytics each receive a copy. |
| `business.europe.order` | No match | No match | Match | Only Analytics receives the message. |

There is no unmatched-message handler in the producer. If none of the currently bound queues matches a published routing key, RabbitMQ discards that message.

### Additional routing examples

These examples explain the existing bindings; they are not published by `producer.py`.

| Hypothetical routing key | Matching consumers |
| --- | --- |
| `user` | User, because `#` can match zero words. |
| `payments` | Payments, because `#` can match zero words. |
| `user.payments` | User and Payments. |
| `user.asia.payments` | User and Payments. |
| `business.asia.order` | None. |
| `europe.order` | None, because `*.europe.*` requires a word before and after `europe`. |

## Prerequisites

- Python 3 with `pip`.
- A running RabbitMQ server accessible on `localhost`.
- The [`pika`](https://pypi.org/project/pika/) Python client.

The scripts use `pika.ConnectionParameters('localhost')`, so pika's defaults apply: port `5672`, virtual host `/`, and the default guest credentials. No custom host, port, credentials, TLS, or virtual host is configured in this project.

### Install the Python dependency

From this directory:

```bash
cd /Users/adnan/Documents/adnanedu/adnanedu/rabbitmq/5-TOPICS
python3 -m pip install pika
```

Using a virtual environment is optional but recommended:

```bash
cd /Users/adnan/Documents/adnanedu/adnanedu/rabbitmq/5-TOPICS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pika
```

### Start RabbitMQ

Use an existing local RabbitMQ installation, or start one with Docker if Docker is available:

```bash
docker run -d --name rabbitmq-topics \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:3-management
```

The management image exposes the RabbitMQ UI at <http://localhost:15672>. This container uses RabbitMQ's local development defaults (`guest` / `guest`); do not use those defaults for a production deployment.

## Run the complete example

Start all consumers **before** running the producer. The queues are temporary, so messages published before a consumer creates and binds its queue are not saved for that consumer.

Open four terminals in `/Users/adnan/Documents/adnanedu/adnanedu/rabbitmq/5-TOPICS`.

**Terminal 1 — Analytics:**

```bash
python3 analyticsconsumer.py
```

**Terminal 2 — Payments:**

```bash
python3 paymentsconsumer.py
```

**Terminal 3 — User:**

```bash
python3 userconsumer.py
```

Each consumer declares the same exchange, creates a different generated queue, adds its binding, prints its startup message, and waits indefinitely.

**Terminal 4 — Producer:**

```bash
python3 producer.py
```

The producer prints:

```text
sent message: A european user paid for something
sent message: A european business ordered goods
```

It then closes its connection and exits. The consumers continue running.

### Expected consumer output

`body` is a Python `bytes` value, so the consumer output includes the `b'...'` prefix. Message order within each individual queue is preserved, but output across separate terminals should not be treated as one globally ordered sequence.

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

Press `Ctrl+C` in each consumer terminal to stop it. Closing a consumer's connection removes its exclusive queue and binding.

## How the scripts work

### Producer

1. Opens a blocking connection and channel to RabbitMQ.
2. Idempotently declares `mytopicexchange` with type `topic`, provided its existing properties are compatible.
3. Publishes `A european user paid for something` with routing key `user.europe.payments`.
4. Publishes `A european business ordered goods` with routing key `business.europe.order`.
5. Closes the connection.

### Consumers

All three consumers follow the same lifecycle:

1. Connect and declare the same topic exchange.
2. Call `queue_declare(queue='', exclusive=True)`. The empty name asks RabbitMQ to generate a unique queue name.
3. Bind that queue to the exchange with the consumer's wildcard pattern.
4. Register a callback that prints the raw message body.
5. Consume with `auto_ack=True` and block in `start_consuming()`.

`exclusive=True` restricts the queue to the declaring connection. A server-named exclusive queue is deleted when that connection closes; it is not durable storage for later application restarts.

## Delivery and reliability notes

This example is intentionally simple and has several important behaviors:

- **At-least-once processing is not implemented.** `auto_ack=True` makes RabbitMQ consider a message delivered as soon as it is sent to the consumer, before the callback completes. A callback failure can therefore lose that delivery.
- **Unmatched messages are discarded.** The producer does not use mandatory returns, publisher confirms, an alternate exchange, or a dead-letter exchange.
- **Queues are ephemeral.** They have generated names, are exclusive to one connection, and disappear when their consumer disconnects.
- **There are no retries or error handlers.** Connection errors, declaration errors, and callback exceptions are not recovered by the scripts.
- **Multiple instances create separate queues.** Starting two copies of the same consumer creates two queues with the same binding, so each instance receives its own copy rather than sharing the workload.
- **Messages are strings on publish and bytes on receive.** pika encodes the outgoing string body; the callback prints the incoming bytes without decoding them.

