import pika
from pika.exchange_type import ExchangeType

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

# Alternate exchange is declared as an argument to the main exchange. 
# This means that if a message cannot be routed to any queue bound to the main exchange, it will be sent to the alternate exchange instead.
channel.exchange_declare(exchange='altexchange', exchange_type=ExchangeType.fanout)

# For the mainexchange this altexchange will be it's alternate exchange. 
# If a message cannot be routed to any queue bound to the mainexchange, it will be sent to the altexchange instead.
channel.exchange_declare(exchange='mainexchange', exchange_type=ExchangeType.direct, arguments={'alternate-exchange': 'altexchange'})

message = 'Hello this is my first message'

channel.basic_publish(exchange='mainexchange', routing_key='test', body=message)

print(f'sent message: {message}')

connection.close()