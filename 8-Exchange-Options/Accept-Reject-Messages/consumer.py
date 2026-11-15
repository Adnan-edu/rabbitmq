import pika
from pika.exchange_type import ExchangeType


# Every message comes in on_message_received() function, will have a delivery tag, which is a unique identifier for the message. We can use this delivery tag to accept or reject the message.
def on_message_received(ch, method, properties, body):

    #ch.basic_ack(delivery_tag=method.delivery_tag, multiple=True)

    # Acknowledge the messages batches of 5 messages. This means that if we have received 10 messages, and we acknowledge the 5th message, then all the previous 4 messages will also be acknowledged. This is useful when we want to acknowledge a batch of messages at once.
    if (method.delivery_tag % 5 == 0):
        # ch.basic_ack(delivery_tag=method.delivery_tag, multiple=True)
        ch.basic_ack(delivery_tag=method.delivery_tag, requeue=False, multiple=True)
        # ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False, multiple=True) # basic_nack - rejects the message and requeue=False means that the message will not be requeued. It will be sent to the dead letter exchange if it is configured. If it is not configured, then the message will be discarded.

    #ch.basic_reject(delivery_tag=method.delivery_tag, requeue=False)

    print(f'Received new message: {method.delivery_tag}')

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

channel.exchange_declare(
    exchange='acceptrejectexchange', 
    exchange_type=ExchangeType.fanout)

channel.queue_declare(queue='letterbox', durable=True)
channel.queue_bind('letterbox', 'acceptrejectexchange', routing_key='samplekey')

channel.basic_consume(queue='letterbox', on_message_callback=on_message_received)

print('Starting Consuming')

channel.start_consuming()