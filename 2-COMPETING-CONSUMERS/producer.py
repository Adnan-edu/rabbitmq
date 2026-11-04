import pika
import time
import random


connection_parameters = pika.ConnectionParameters('localhost')
connection = pika.BlockingConnection(connection_parameters) # One tcp connection can have multiple channels
channel = connection.channel() # Create a default channel

channel.queue_declare(queue='letterbox', durable=True)  # durable=True: RabbitMQ 4 deprecated transient (non-durable) queues by default; both producer and consumer must declare the same queue as durable, otherwise ConnectionClosedByBroker error

messageId = 1

while True:
    # Everything has to go through exchange 
    # Will use default exchange, which is a direct exchange with no name
    message = f'Sending messageId: {messageId}'
    channel.basic_publish(exchange='', routing_key='letterbox', body=message) # Publish
    print(f" [x] Sent Message '{message}'")
    time.sleep(random.randint(1, 4))  # Wait for 1-6 seconds before sending the next message

    messageId += 1