import pika
import time
import random

def on_message_received(ch, method, properties, body):
    processing_time = random.randint(1, 6)
    print(f"received :{body}, will take {processing_time} seconds to process")
    time.sleep(processing_time)
    ch.basic_ack(delivery_tag=method.delivery_tag)  # basic_ack: tells RabbitMQ that the message has been processed and it can be removed from the queue. If you don't acknowledge the message, RabbitMQ will think that the message is still being processed and will not send it to any other consumer. This is important for ensuring that messages are not lost if a consumer dies while processing a message.
    print(f"done processing :{body}")


connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

channel.queue_declare(queue='letterbox', durable=True)  # durable=True: RabbitMQ 4 deprecated transient (non-durable) queues by default; both producer and consumer must declare the same queue as durable, otherwise ConnectionClosedByBroker error

channel.basic_qos(prefetch_count=1)  # prefetch_count=1: tells RabbitMQ not to give more than one message to a worker at a time. Or, in other words, don't dispatch a new message to a worker until it has processed and acknowledged the previous one. Instead, it will dispatch it to the next worker that is not still busy.

channel.basic_consume(queue='letterbox',  on_message_callback=on_message_received)

print("Starting Consuming")

channel.start_consuming()