# Other RabbitMQ Exchange Patterns

Three small [Pika](https://pika.readthedocs.io/) examples demonstrate headers-based routing, exchange-to-exchange routing, and consistent hashing. All scripts connect to RabbitMQ at `localhost`; the workflows below describe the actual code, while the images illustrate the general concepts.

## Prerequisites

- RabbitMQ running on `localhost:5672` ([Docker setup guide](../install-rabbitmq-macos-docker.md)).
- Python and Pika installed in the same environment:

  ```bash
  python -m pip install pika
  ```

Run the commands from the **repository root**. Start each consumer first and leave it running, then use another terminal for its producer; press `Ctrl+C` to stop a consumer. The first two examples share the durable queue name `letterbox`, so run them one at a time to avoid competing consumers or stale bindings affecting the demo.

## 1. Headers Exchange

Files: [`producer.py`](Headers-Exchange/producer.py) · [`consumer.py`](Headers-Exchange/consumer.py)

![Headers exchange concept](1-The-Header-Exchange.png)

A **headers exchange** routes using message headers rather than the routing key.

| Component | Code configuration |
| --- | --- |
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

## 2. Exchange-to-Exchange Routing

Files: [`producer.py`](Exchange-Exchange/producer.py) · [`consumer.py`](Exchange-Exchange/consumer.py)

![Exchange-to-exchange routing concept](1-Exchange-To-Exchange-Routing.png)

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
# Terminal 1: create the queue binding before publishing
python 7-OTHER-EXCHANGES/Exchange-Exchange/consumer.py

# Terminal 2
python 7-OTHER-EXCHANGES/Exchange-Exchange/producer.py
```

Expected consumer output:

```text
Starting Consuming
received new message: b'This message has gone through multiple exchanges'
```

> The supplied image uses `Green` and `Black` as conceptual routing keys; this implementation uses an empty routing key and an empty exchange-binding key.

## 3. Consistent Hashing Exchange

Files: [`producer.py`](Consistant-Hashing-Exchange/producer.py) · [`consumer.py`](Consistant-Hashing-Exchange/consumer.py) · [Detailed plugin setup](Consistant-Hashing-Exchange/SetUp.md)

![Consistent hashing exchange concept](1-The-Consistent-Hashing.png)

The `x-consistent-hash` exchange hashes each message's routing key and selects a bound queue. It is useful for distributing related messages consistently across queues.

Enable the RabbitMQ plugin once inside the container:

```bash
docker exec rabbitmq rabbitmq-plugins enable rabbitmq_consistent_hash_exchange
```

| Component | Code configuration |
| --- | --- |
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

These examples use `auto_ack=True` and do not mark published messages as persistent; they are intended for local routing demonstrations rather than production reliability.
