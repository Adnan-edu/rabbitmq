import pika
from pika.exchange_type import ExchangeType

def on_message_received(ch, method, properties, body):
    print(f'User - received new message: {body}')

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

# Need to use different exchange name 'mytopicexchange' to avoid conflict already declared exchange 'routing' which is of type direct
channel.exchange_declare(exchange='mytopicexchange', exchange_type=ExchangeType.topic) # Using topic exchange for user consumer

queue = channel.queue_declare(queue='', exclusive=True)

channel.queue_bind(exchange='mytopicexchange', queue=queue.method.queue, routing_key='user.#')

channel.basic_consume(queue=queue.method.queue, auto_ack=True,
    on_message_callback=on_message_received)

print('User Starting Consuming')

channel.start_consuming()