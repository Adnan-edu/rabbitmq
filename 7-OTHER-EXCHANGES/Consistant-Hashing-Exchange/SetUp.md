# Consistent Hash Exchange — Setup (macOS + Docker)

This guide walks through enabling the `rabbitmq_consistent_hash_exchange` plugin on a RabbitMQ container running on macOS, then running the producer/consumer example.

The `x-consistent-hash` exchange routes messages to queues based on a hash of the routing key, so the same routing key always lands on the same queue.

---

## Prerequisites

- macOS with [Docker Desktop](https://www.docker.com/products/docker-desktop) installed and running
- The `rabbitmq` container running (see [Install RabbitMQ on macOS Using Docker](../install-rabbitmq-macos-docker.md))
- The `uv` project environment activated:

```bash
source .venv/bin/activate
```

- Python package `pika` installed (used by `producer.py` and `consumer.py`):

```bash
uv add pika
```

> `pika` is already installed in this project's `.venv` (v1.4.4). Run the `uv add` command only if it's missing.

---

## Step 1 — Confirm RabbitMQ is running

```bash
docker ps
```

You should see the `rabbitmq` container (`rabbitmq:4-management`) with status `Up`.

If it isn't running, start it (from the repo root):

```bash
docker run -d \
  --hostname my-rabbit \
  --name rabbitmq \
  -p 5672:5672 \
  -p 15672:15672 \
  rabbitmq:4-management
```

---

## Step 2 — Enable the consistent hash exchange plugin

Because RabbitMQ runs inside a Docker container, `rabbitmq-plugins` must be executed **inside the container** via `docker exec` (not on your Mac host):

```bash
docker exec rabbitmq rabbitmq-plugins enable rabbitmq_consistent_hash_exchange
```

Expected output:

```
Enabling plugins on node rabbit@my-rabbit:
rabbitmq_consistent_hash_exchange
The following plugins have been enabled:
  rabbitmq_consistent_hash_exchange
started 1 plugins.
```

> The correct plugin name is `rabbitmq_consistent_hash_exchange`. The management UI plugin (`rabbitmq_management`) should already be enabled, giving you the dashboard at http://localhost:15672.

---

## Step 3 — Verify the plugin is enabled

```bash
# List all enabled plugins
docker exec rabbitmq rabbitmq-plugins list

# Or check just the consistent hash plugin
docker exec rabbitmq rabbitmq-plugins list | grep consistent_hash
```

You should see `rabbitmq_consistent_hash_exchange` listed (with `[E]` or `E` depending on the RabbitMQ version).

You can also confirm via the Management UI: http://localhost:15672 → **Admin** → **Plugins**.

---

## Step 4 — Run the producer and consumer

Open two terminal tabs, both inside the repo root, and activate the venv in each:

```bash
source .venv/bin/activate
```

### Terminal 1 — Start the consumer

```bash
cd 7-OTHER-EXCHANGES/Consistant-Hashing-Exchange
python consumer.py
```

Expected output:

```
Starting Consuming
```

### Terminal 2 — Publish a message

```bash
cd 7-OTHER-EXCHANGES/Consistant-Hashing-Exchange
python producer.py
```

Expected output:

```
sent message: Hello hash the routing key and pass me on please!
```

The consumer should print:

```
queue 1 received new message: b'Hello hash the routing key and pass me on please!'
queue 2 received new message: b'Hello hash the routing key and pass me on please!'
```

> Both queues are bound with the same routing key (`'1'`), so with consistent hashing both receive the message. In a real consistent-hash scenario you'd bind queues to different routing keys so each distinct hash lands on a specific queue.

---

## Day-to-day Docker commands

```bash
# View broker logs
docker logs -f rabbitmq

# Stop the container (data persists if you used a volume)
docker stop rabbitmq

# Start it again
docker start rabbitmq

# Remove the container
docker rm rabbitmq

# Execute a shell inside the container
docker exec -it rabbitmq bash
```
