# Install RabbitMQ on macOS Using Docker

A step-by-step guide to running RabbitMQ in a Docker container on macOS (Mac OS X), using Docker Desktop.  
All steps were verified against the [official RabbitMQ Docker image](https://hub.docker.com/_/rabbitmq) and the [RabbitMQ Docker Setup Guide](https://www.svix.com/resources/guides/rabbitmq-docker-setup-guide/) (fetched via the Decodo Web Data API).

---

## What this guide covers

- Installing Docker Desktop for Mac (if you don't already have it)
- Pulling the official RabbitMQ image
- Running RabbitMQ as a container with the Management UI
- Persisting data with a Docker volume
- Running RabbitMQ with Docker Compose (recommended for local development)
- Verifying RabbitMQ is running and connecting to it
- Common macOS/Docker Desktop troubleshooting tips

---

## Prerequisites

- A Mac running macOS
- [Docker Desktop for Mac](https://www.docker.com/products/docker-desktop) installed and running
- Terminal (iTerm2, Terminal.app, or VS Code integrated terminal)

---

## Step 0 — Install Docker Desktop for Mac (if needed)

1. Download Docker Desktop from https://www.docker.com/products/docker-desktop (choose the **Mac with Apple chip** or **Mac with Intel chip** version depending on your Mac).
2. Open the downloaded `.dmg` and drag Docker into your Applications folder.
3. Launch Docker Desktop from Applications and wait for the Docker engine to start (the whale icon in the menu bar stops spinning).
4. Verify the installation:

```bash
docker --version
docker compose version
```

You should see version numbers for both Docker CLI and Docker Compose.

> **Note:** On Apple Silicon (M1/M2/M3) Macs, Docker Desktop runs Linux containers natively via a lightweight VM, so the RabbitMQ `linux/arm64` image is pulled automatically. No extra configuration is needed.

---

## Step 1 — Pull the official RabbitMQ image

Pull the RabbitMQ image that includes the **management plugin** (gives you a web-based UI at port 15672):

```bash
docker pull rabbitmq:4-management
```

Available tags (from Docker Hub):

| Tag | Description |
|-----|-------------|
| `rabbitmq:4-management` | Broker + management UI (recommended) |
| `rabbitmq:4` | Broker only (no UI) |
| `rabbitmq:4-alpine` | Smaller Alpine-based image |
| `rabbitmq:4-management-alpine` | Smaller image with UI |

> Use `3-management` instead of `4-management` if you need the older RabbitMQ 3.x line. The commands in this guide work for both.

---

## Step 2 — Run a basic RabbitMQ container

Start RabbitMQ detached, mapping the two default ports:

- `5672` — AMQP protocol port (used by your apps)
- `15672` — Management UI (web dashboard)

```bash
docker run -d \
  --hostname my-rabbit \
  --name rabbitmq \
  -p 5672:5672 \
  -p 15672:15672 \
  rabbitmq:4-management
```

Flag meanings:

| Flag | Purpose |
|------|---------|
| `-d` | Run in detached mode (background) |
| `--hostname my-rabbit` | Sets the container hostname. RabbitMQ stores data keyed by node name, which defaults to the hostname. Setting this explicitly prevents a random hostname on every restart. |
| `--name rabbitmq` | Gives the container a friendly name |
| `-p 5672:5672` | Maps host port 5672 → container port 5672 |
| `-p 15672:15672` | Maps host port 15672 → container port 15672 |

---

## Step 3 — Open the Management UI

1. Open your browser and go to: http://localhost:15672
2. Log in with the default credentials:
   - **Username:** `guest`
   - **Password:** `guest`

> The `guest` user can only connect from `localhost`. From your Mac (host), this works fine. From another container or a remote host, `guest` will be rejected — see Step 5 to set custom credentials.

You should see the RabbitMQ Management dashboard with the "Overview" tab showing one running node.

---

## Step 4 — Run with custom credentials and persistent data (recommended)

For real local development, you should:

- Set your own username/password
- Mount a volume so queues/messages survive container restarts

### Option A: One-shot `docker run`

```bash
docker run -d \
  --hostname my-rabbit \
  --name rabbitmq \
  -p 5672:5672 \
  -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=app \
  -e RABBITMQ_DEFAULT_PASS=change-me \
  -v rabbitmq-data:/var/lib/rabbitmq \
  rabbitmq:4-management
```

| Addition | Purpose |
|----------|---------|
| `-e RABBITMQ_DEFAULT_USER=app` | Sets the default admin user |
| `-e RABBITMQ_DEFAULT_PASS=change-me` | Sets the default password |
| `-v rabbitmq-data:/var/lib/rabbitmq` | Persists RabbitMQ data in a named Docker volume |

> `RABBITMQ_DEFAULT_USER` / `RABBITMQ_DEFAULT_PASS` are only read when the data directory is empty. If you already started the container without a volume, change the password later via the Management UI or `rabbitmqctl`.

### Option B: Docker Compose (recommended)

Create a `docker-compose.yml` file in your project folder:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    container_name: rabbitmq
    hostname: my-rabbit
    ports:
      - "5672:5672"
      - "15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: app
      RABBITMQ_DEFAULT_PASS: change-me
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  rabbitmq-data:
```

Start it:

```bash
docker compose up -d
```

Stop it:

```bash
docker compose down
```

The named volume `rabbitmq-data` persists after `docker compose down`, so your queues and messages survive restarts.

---

## Step 5 — Verify RabbitMQ is running

```bash
# 1. Check the container is up
docker ps

# 2. View the broker logs (look for "Server startup complete")
docker logs rabbitmq

# 3. Confirm the node is up and list listeners
docker exec rabbitmq rabbitmq-diagnostics -q status

# 4. List queues (empty on a fresh broker — expected)
docker exec rabbitmq rabbitmqctl list_queues
```

Open http://localhost:15672 in your browser and log in with `app` / `change-me` (or `guest` / `guest` if you used the defaults). The Overview tab should show one running node.

---

## Step 6 — Connect your application

| From | Connection string |
|------|-------------------|
| Your Mac (host) | `amqp://app:change-me@localhost:5672/` |
| Another container on the same Docker network / Compose file | `amqp://app:change-me@rabbitmq:5672/` |

> Never use `localhost` from *inside* a container to reach RabbitMQ — `localhost` refers to the container itself. Use the service name (`rabbitmq`) instead.

---

## Useful day-to-day commands

```bash
# View logs
docker logs -f rabbitmq

# Stop the container
docker stop rabbitmq

# Start it again (data preserved if you used a volume)
docker start rabbitmq

# Remove the container (data in named volume is preserved)
docker rm rabbitmq

# Remove container AND its data volume (destructive)
docker rm -v rabbitmq
docker volume rm rabbitmq-data

# Execute commands inside the container
docker exec -it rabbitmq bash
docker exec rabbitmq rabbitmqctl status
docker exec rabbitmq rabbitmq-plugins list

# Restart with Compose
docker compose restart rabbitmq
```

---

## macOS / Docker Desktop troubleshooting

| Issue | Fix |
|-------|-----|
| `docker: command not found` | Docker Desktop isn't running or not installed. Open Docker Desktop from Applications and wait for it to finish starting. |
| `Bind for 0.0.0.0:5672 failed: port is already allocated` | Something else (e.g., an older RabbitMQ, a dev server) is using port 5672. Change the host port: `-p 5673:5672`, then connect on `localhost:5673`. |
| Container exits immediately | Check `docker logs rabbitmq`. Common causes: missing hostname (random node name on restart with existing data), or wrong permissions on a bind-mounted volume. |
| Management UI won't load | Confirm port 15672 is mapped (`-p 15672:15672`) and visit http://localhost:15672 (not https by default). |
| `guest` login rejected from your app | `guest` only works from localhost. Use custom credentials via `RABBITMQ_DEFAULT_USER` / `RABBITMQ_DEFAULT_PASS`, or connect from the host machine. |
| Data lost after restart | You didn't mount a volume. Recreate the container with `-v rabbitmq-data:/var/lib/rabbitmq` or use Docker Compose. |
| Docker Desktop using too much memory | RabbitMQ's default memory high watermark is based on total host memory. For local dev on a constrained Mac, set `vm_memory_high_watermark` in a `rabbitmq.conf` and mount it at `/etc/rabbitmq/rabbitmq.conf`. |

---

## Sources

- [RabbitMQ Docker Official Image (Docker Hub)](https://hub.docker.com/_/rabbitmq)
- [RabbitMQ Docker Setup Guide — Svix](https://www.svix.com/resources/guides/rabbitmq-docker-setup-guide/)
- [Docker Desktop for Mac](https://www.docker.com/products/docker-desktop)

Content fetched and verified with the Decodo Web Data API on 2026-11-04.
