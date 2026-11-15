# RabbitMQ Exchange Options

Three Pika examples demonstrate different ways to handle message delivery: an **alternate exchange** for unroutable publications, a **dead-letter exchange** for expired messages, and **consumer acknowledgements/rejection** for explicit delivery settlement. The box diagrams and workflows below describe the actual Python code.

**Common setup:** RabbitMQ must be available at `localhost:5672`, and Pika must be installed in the Python environment. See the [RabbitMQ setup guide](../install-rabbitmq-macos-docker.md), then install the client if needed:

```bash
python -m pip install pika
```

Run all commands from the **repository root**. Start the consumer before its producer, leave the consumer running, and press `Ctrl+C` to stop it. Message bodies are published as strings but printed as Python `bytes`, so received output includes the `b'...'` prefix.

> **Run the examples independently.** The alternate- and dead-letter examples reuse `mainexchange` and `mainexchangequeue` with incompatible declaration arguments. RabbitMQ does not allow an existing resource to be redeclared with different properties. Use a fresh broker/virtual host, or remove the old demo exchange and queues through the management UI before switching examples. Durable queues can also retain messages between runs.

## 1. Alternate Exchange

Files: [`producer.py`](Alternate-Exchange/producer.py) · [`consumer.py`](Alternate-Exchange/consumer.py)

An **alternate exchange** receives a publication only when the original exchange cannot route it to any queue. It is a routing fallback, not a second copy of every successful delivery and not a handler for consumer failures.

| Component | Configuration in this example |
| --- | --- |
| Main exchange | `mainexchange`, type `direct`, with `alternate-exchange: altexchange` |
| Main queue | Durable `mainexchangequeue`, bound with key `test` |
| Alternate exchange | `altexchange`, type `fanout` |
| Alternate queue | Durable `altexchangequeue`, bound to `altexchange` |
| Default publication | Body `Hello this is my first message`, routing key `test` |

### Box diagram

Solid arrows show the default `test` publication. The dashed arrow is used only for an unmatched routing key.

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

    classDef producer fill:#E8F1FF,stroke:#2563EB,color:#1E293B;
    classDef broker fill:#FFF7E6,stroke:#D97706,color:#1E293B;
    classDef fallback fill:#F3E8FF,stroke:#9333EA,color:#1E293B;
    classDef consumer fill:#EAF8EF,stroke:#289B4F,color:#1E293B;
    class P producer;
    class MX,MQ broker;
    class AX,AQ fallback;
    class MC,AC consumer;
```

### Detailed workflow

1. The consumer declares `altexchange` as a fanout exchange, then declares `mainexchange` as a direct exchange whose `alternate-exchange` argument names `altexchange`.
2. It declares both durable queues. `mainexchangequeue` is bound to the main exchange with `test`; `altexchangequeue` is bound to the alternate exchange without a routing key, which is sufficient for a fanout exchange.
3. The consumer registers a separate callback for each queue and enters `start_consuming()`.
4. The producer idempotently declares compatible exchanges, publishes one message to `mainexchange` with routing key `test`, prints its sent message, and closes its connection.
5. With the code unchanged, `test` exactly matches the main queue binding. RabbitMQ routes the message to `mainexchangequeue`, and the main callback prints it. **The alternate exchange is not involved in this default run.**
6. To exercise the fallback, temporarily change the producer's routing key to a value with no main binding, such as `unknown`. The direct exchange cannot route that publication, so RabbitMQ forwards it to `altexchange`. The fanout exchange sends it to `altexchangequeue`, whose callback prints the `Alt - ...` line.
7. If the main exchange routes a publication to at least one queue, the alternate exchange is not used. If the alternate exchange also has no usable route and no further alternate exchange, the message is discarded.

### Run and observe

```bash
# Terminal 1: create both queues and bindings, then consume
python 8-Exchange-Options/Alternate-Exchange/consumer.py

# Terminal 2: publish once using routing key test
python 8-Exchange-Options/Alternate-Exchange/producer.py
```

Default consumer output:

```text
Starting Consuming
Main - received new message: b'Hello this is my first message'
```

After changing only the producer's routing key to `unknown` and running it again, the fallback callback instead prints:

```text
Alt - received new message: b'Hello this is my first message'
```

**Acknowledgement caveat:** neither alternate-example callback calls `basic_ack`, and `basic_consume` defaults to `auto_ack=False`. Consequently, printing a message does not settle it. Deliveries remain unacknowledged while the consumer is connected and become eligible for redelivery after its channel closes. This is suitable only as a minimal routing demonstration.

## 2. Dead-Letter Exchange (TTL Expiry)

Files: [`producer.py`](DeadLetter-Exchange/producer.py) · [`consumer.py`](DeadLetter-Exchange/consumer.py)

A **dead-letter exchange (DLX)** is a normal exchange to which RabbitMQ republishes dead-lettered messages. Messages can be dead-lettered after rejection without requeueing, TTL expiry, queue-length overflow, or exceeding a quorum queue's delivery limit. **This code demonstrates queue-level TTL expiry only.**

| Component | Configuration in this example |
| --- | --- |
| Main exchange | `mainexchange`, type `direct` |
| Source queue | Durable `mainexchangequeue`, bound with key `test` |
| Source-queue arguments | `x-message-ttl: 1000` milliseconds and `x-dead-letter-exchange: dlx` |
| Dead-letter exchange | `dlx`, type `fanout` |
| Dead-letter queue | Durable `deadletterqueue`, bound to `dlx` |
| Publication | Body `This message might expire`, routing key `test` |

### Box diagram

The message first follows the ordinary direct-exchange route. It moves to the DLX only after sitting in the main queue beyond the configured TTL because no main-queue consumer is registered.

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

    NONE["No main-queue consumer<br/>callback defined but unused"]
    C["Dead-letter callback<br/>consumer.py"]
    ACK["basic_ack<br/>single delivery"]

    P -->|"basic_publish"| MX
    NONE -.->|"message waits in queue"| MQ
    DQ -->|"dead-letter delivery"| C
    C --> ACK

    classDef producer fill:#E8F1FF,stroke:#2563EB,color:#1E293B;
    classDef broker fill:#FFF7E6,stroke:#D97706,color:#1E293B;
    classDef deadletter fill:#F3E8FF,stroke:#9333EA,color:#1E293B;
    classDef consumer fill:#EAF8EF,stroke:#289B4F,color:#1E293B;
    classDef inactive fill:#F1F5F9,stroke:#64748B,color:#334155,stroke-dasharray:5 5;
    class P producer;
    class MX,MQ broker;
    class DX,DQ deadletter;
    class C,ACK consumer;
    class NONE inactive;
```

### Detailed workflow

1. The consumer declares the direct `mainexchange` and the fanout `dlx`. A DLX does not require a special exchange type; its dead-letter role comes from the source queue's arguments.
2. It declares `mainexchangequeue` with `x-dead-letter-exchange: dlx` and `x-message-ttl: 1000`, then binds that queue to `mainexchange` using `test`. These arguments configure the **queue**, not `mainexchange`.
3. It declares and binds `deadletterqueue` to `dlx`, then registers consumption from that queue only. Although `main_queue_on_message_received` is defined, there is no `basic_consume(queue='mainexchangequeue', ...)` call, so that callback never runs in this example.
4. The producer publishes one message with routing key `test` and closes. The direct exchange routes it normally to `mainexchangequeue`.
5. With no main consumer, the message remains ready in that queue. After its 1000 ms queue TTL expires, RabbitMQ dead-letters it by republishing it to `dlx`.
6. No `x-dead-letter-routing-key` is configured, so the original routing key (`test`) is retained. The DLX is a fanout exchange and ignores that key, routing the message to every queue bound to it—in this case, `deadletterqueue`.
7. The dead-letter callback prints the body and calls `basic_ack(method.delivery_tag)`. Because `multiple` is not set, only that delivery is acknowledged. Unlike the other two examples, this callback explicitly settles its deliveries.

The `BasicProperties` import in the producer is unused. No per-message expiration property is supplied; the 1000 ms timeout comes entirely from `x-message-ttl` on the source queue.

### Run and observe

```bash
# Terminal 1: create the source and dead-letter topology, then consume
python 8-Exchange-Options/DeadLetter-Exchange/consumer.py

# Terminal 2: publish one message to the main exchange
python 8-Exchange-Options/DeadLetter-Exchange/producer.py
```

After the TTL has elapsed, the consumer should print:

```text
Starting Consuming
Dead letter - received new message: b'This message might expire'
```

No `Main - received new message: ...` line should appear because the main callback is never registered. Expiry is not a hard real-time timer: a message becomes eligible for expiry after its TTL, and broker processing or queueing can make the observable dead-letter delivery later than exactly one second. Start the consumer first so the queue arguments and DLX binding exist before publication.

## 3. Accept, Acknowledge, and Reject Messages

Files: [`producer.py`](Accept-Reject-Messages/producer.py) · [`consumer.py`](Accept-Reject-Messages/consumer.py)

With manual acknowledgements, RabbitMQ waits for the consumer to settle each delivery. A positive acknowledgement (`basic_ack`) confirms successful processing; `basic_nack` or `basic_reject` can reject one or more deliveries and either requeue them or discard/dead-letter them. This example's active code attempts a **cumulative acknowledgement every fifth delivery tag**, while its rejection calls are commented out.

| Component | Configuration in this example |
| --- | --- |
| Exchange | `acceptrejectexchange`, type `fanout` |
| Queue | Durable `letterbox`, bound with `samplekey` (the fanout exchange ignores the key) |
| Publication loop | Publishes `Lets send this`, prints it, then waits for `input()` before the next iteration |
| Consumption | `basic_consume` with its default `auto_ack=False`, so settlement is manual |
| Active settlement attempt | Every delivery tag divisible by `5`, using `basic_ack(..., multiple=True)` |
| Commented alternatives | `basic_nack(..., multiple=True, requeue=False)` and `basic_reject(..., requeue=False)` |

### Box diagram

The diagram separates ordinary unacknowledged deliveries, the intended fifth-delivery acknowledgement, the current API error, and the inactive rejection alternatives.

```mermaid
flowchart TD
    P["producer.py<br/>publishes in a loop"]
    X["acceptrejectexchange<br/>fanout"]
    Q["letterbox<br/>durable queue"]
    C["on_message_received<br/>manual acknowledgement mode"]
    CHECK["delivery_tag % 5 == 0"]
    U["Other tags<br/>remain unacknowledged"]
    A["Every fifth tag<br/>basic_ack(multiple=True)<br/>cumulative acknowledgement intended"]
    ERR["Actual code adds invalid requeue=False<br/>Pika raises TypeError"]
    R["Commented alternatives<br/>basic_nack / basic_reject"]
    D["requeue=False; no DLX<br/>messages discarded"]

    P -->|"publish"| X
    X -->|"fanout"| Q
    Q -->|"delivery + tag"| C
    C --> CHECK
    CHECK -->|"other tags"| U
    CHECK -->|"every fifth tag"| A
    A -->|"actual active call"| ERR
    C -.->|"inactive unless uncommented"| R
    R -.-> D

    classDef producer fill:#E8F1FF,stroke:#2563EB,color:#1E293B;
    classDef broker fill:#FFF7E6,stroke:#D97706,color:#1E293B;
    classDef consumer fill:#EAF8EF,stroke:#289B4F,color:#1E293B;
    classDef pending fill:#F1F5F9,stroke:#64748B,color:#334155;
    classDef error fill:#FDECEC,stroke:#DC2626,color:#7F1D1D;
    classDef optional fill:#F3E8FF,stroke:#9333EA,color:#1E293B;
    class P producer;
    class X,Q broker;
    class C,CHECK,A consumer;
    class U pending;
    class ERR error;
    class R,D optional;
```

### Detailed workflow

1. Both scripts declare the same fanout exchange. The consumer declares durable `letterbox`, binds it with `samplekey`, registers `on_message_received`, and starts consuming. Fanout routing ignores the publication and binding keys.
2. The producer enters an infinite loop. Each iteration publishes one copy of `Lets send this`, prints `sent message: Lets send this`, and calls `input()`. Press **Enter** to allow the next publication; the producer does not exit on its own.
3. Because `auto_ack=False` is left at its default, RabbitMQ does not consider a delivery acknowledged merely because the callback received or printed it.
4. Each callback receives a `method` object containing a delivery tag. Delivery tags are scoped to the channel and increase with deliveries on that channel; they are not permanent message IDs. On a fresh channel used only by this consumer, the first tags are normally `1`, `2`, `3`, and so on.
5. For tags not divisible by `5`, the active code performs no acknowledgement or rejection and proceeds to `print(f'Received new message: {method.delivery_tag}')`. Those deliveries remain unacknowledged.
6. When a tag is divisible by `5`, the intended `multiple=True` behaviour is to acknowledge every outstanding delivery on the channel up to and including that tag. Thus an acknowledgement at tag `5` covers tags `1` through `5`; one at tag `10` covers outstanding tags `6` through `10`.
7. **The current active call does not achieve that behaviour.** It passes `requeue=False` to `basic_ack`, but Pika's `basic_ack` accepts only `delivery_tag` and `multiple`. On the fifth delivery, Pika raises a `TypeError` about the unexpected `requeue` keyword before sending the acknowledgement. The `requeue` argument belongs to `basic_nack` and `basic_reject`, not `basic_ack`.
8. The `basic_nack` and `basic_reject` lines are commented alternatives, so they do not currently run. If enabled with `requeue=False`, RabbitMQ would dead-letter the affected messages when a DLX is configured, or discard them when none is configured. `letterbox` has no DLX in this example. With `requeue=True`, RabbitMQ would instead make them eligible for redelivery.

To run the intended cumulative-acknowledgement demonstration, the active call must be:

```python
if method.delivery_tag % 5 == 0:
    ch.basic_ack(delivery_tag=method.delivery_tag, multiple=True)
```

The commented `basic_nack` and `basic_reject` statements should remain alternatives, not be enabled together with the acknowledgement for the same delivery.

### Run and observe

```bash
# Terminal 1
python 8-Exchange-Options/Accept-Reject-Messages/consumer.py

# Terminal 2: publishes once, then waits for Enter before each next message
python 8-Exchange-Options/Accept-Reject-Messages/producer.py
```

With the code exactly as supplied and a fresh consumer channel, the consumer prints tags `1` through `4`, then fails on tag `5` with an error containing:

```text
TypeError: ... got an unexpected keyword argument 'requeue'
```

After removing the unsupported `requeue=False` argument as shown above, the fifth delivery is acknowledged cumulatively and its print statement is reached:

```text
Starting Consuming
Received new message: 1
Received new message: 2
Received new message: 3
Received new message: 4
Received new message: 5
```

Unacknowledged deliveries become eligible for requeueing when the consumer's channel closes. The example sets no prefetch limit with `basic_qos`, no publisher confirms, and no persistent message properties, so it should not be treated as a production reliability pattern.
