import pika
from pika.exchange_type import ExchangeType

connection_parameters = pika.ConnectionParameters('localhost')
connection = pika.BlockingConnection(connection_parameters) # One tcp connection can have multiple channels
channel = connection.channel() # Create a default channel

channel.exchange_declare(exchange='pubsub', exchange_type=ExchangeType.fanout) # Declare an exchange of type fanout

# Everything has to go through exchange 
# Will use default exchange, which is a direct exchange with no name
message = 'Hello I want to broadcast this message to all subscribers'
channel.basic_publish(exchange='pubsub', routing_key='', body=message) # Publish
print(f" [x] Sent Message '{message}'")

connection.close() # Close the connection