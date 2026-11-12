import pika
def on_message_received(ch, method, properties, body):
    print(f'received new message: {body}')

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

channel.exchange_declare(exchange='secondexchange', exchange_type='fanout')

channel.queue_declare(queue='letterbox', durable=True)

channel.queue_bind('letterbox', 'secondexchange') # Bind the secondexchange with the letterbox queue. When secondexchange receives a message, it will forward it to the letterbox queue.

channel.basic_consume(queue='letterbox', auto_ack=True,
    on_message_callback=on_message_received) # When letter box receives a message, it will call the on_message_received function to process the message.

print('Starting Consuming')

channel.start_consuming()