import pika
from pika.exchange_type import ExchangeType

def deadletter_queue_on_message_received(ch, method, properties, body):
    print(f'Dead letter - received new message: {body}')
    ch.basic_ack(method.delivery_tag)

def main_queue_on_message_received(ch, method, properties, body):
    print(f'Main - received new message: {body}')

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

channel.exchange_declare(
    exchange='mainexchange', 
    exchange_type=ExchangeType.direct)

channel.exchange_declare(
    exchange='dlx',
    exchange_type=ExchangeType.fanout
)

# Expire messages in the mainexchangequeue after 1000 milliseconds (1 second) and send them to the
# dead letter exchange (dlx) if they are not consumed within that time frame.
channel.queue_declare(
    queue='mainexchangequeue', 
    arguments={'x-dead-letter-exchange': 'dlx',  'x-message-ttl' : 1000}, durable=True)
channel.queue_bind('mainexchangequeue', 'mainexchange', 'test') # No consumer for mainexchangequeue to make them expire and go to the dead letter exchange.

channel.queue_declare('deadletterqueue', durable=True)
channel.queue_bind('deadletterqueue', 'dlx')
channel.basic_consume(queue='deadletterqueue', on_message_callback=deadletter_queue_on_message_received)

print('Starting Consuming')

channel.start_consuming()