import pika

connection_parameters = pika.ConnectionParameters('localhost')

connection = pika.BlockingConnection(connection_parameters)

channel = connection.channel()

channel.exchange_declare(exchange='firstexchange', exchange_type='direct')

channel.exchange_declare(exchange='secondexchange', exchange_type='fanout')

# Bind the two exchanges together.
# Bind secondexchange to firstexchange. 
# When firstexchange receives a message, it checks if there are any bindings to other exchanges. 
# If there is a binding, it will forward the message to the bound exchange. 
# In this case, when firstexchange receives a message, it will forward it to secondexchange.

channel.exchange_bind('secondexchange', 'firstexchange') 

message = "This message has gone through multiple exchanges"

channel.basic_publish(exchange='firstexchange', routing_key='', body=message)

print(f"sent message: {message}")

connection.close()