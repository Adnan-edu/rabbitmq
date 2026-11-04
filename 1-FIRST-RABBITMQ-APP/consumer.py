import pika

def on_message_received(ch, method, properties, body):
    print(f"received new message: {body}")

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

channel.queue_declare(queue='letterbox', durable=True)  # durable=True: RabbitMQ 4 deprecated transient (non-durable) queues by default; both producer and consumer must declare the same queue as durable, otherwise ConnectionClosedByBroker error

channel.basic_consume(queue='letterbox', auto_ack=True,
    on_message_callback=on_message_received)

print("Starting Consuming")

channel.start_consuming()