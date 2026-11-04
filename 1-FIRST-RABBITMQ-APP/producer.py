import pika

connection_parameters = pika.ConnectionParameters('localhost')
connection = pika.BlockingConnection(connection_parameters) # One tcp connection can have multiple channels
channel = connection.channel() # Create a default channel

channel.queue_declare(queue='letterbox', durable=True)  # durable=True: RabbitMQ 4 deprecated transient (non-durable) queues by default; both producer and consumer must declare the same queue as durable, otherwise ConnectionClosedByBroker error

# Everything has to go through exchange 
# Will use default exchange, which is a direct exchange with no name
message = 'Hello this is my first message!'
channel.basic_publish(exchange='', routing_key='letterbox', body=message) # Publish
print(f" [x] Sent Message '{message}'")

connection.close() # Close the connection