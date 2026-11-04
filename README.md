# rabbitmq

RabbitMQ learning project with a first producer/consumer app.

## Structure

- `main.py` — root entry point
- `1-FIRST-RABBITMQ-APP/` — first RabbitMQ app
  - `producer.py` — publishes a message to the `letterbox` queue
  - `consumer.py` — consumes messages from the `letterbox` queue
- `install-rabbitmq-macos-docker.md` — guide to run RabbitMQ on macOS with Docker

## Run the app

```bash
# Start RabbitMQ (Docker)
docker run -d --hostname my-rabbit --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management

# Install dependencies
pip install pika

# Terminal 1: start the consumer
python 1-FIRST-RABBITMQ-APP/consumer.py

# Terminal 2: send a message
python 1-FIRST-RABBITMQ-APP/producer.py
```
