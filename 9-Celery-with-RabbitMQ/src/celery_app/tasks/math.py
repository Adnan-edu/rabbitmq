"""Math tasks for the Celery application.

Defines the ``add`` task that demonstrates asynchronous execution
with RabbitMQ as the message broker.
"""

from celery_app.app import app


@app.task(name="celery_app.tasks.math.add")
def add(x: int, y: int) -> int:
    """Add two numbers asynchronously.

    Args:
        x: First number.
        y: Second number.

    Returns:
        The sum of ``x`` and ``y``.
    """
    return x + y


@app.task(name="celery_app.tasks.math.divide")
def divide(x: float, y: float) -> float:
    """Divide two numbers asynchronously.

    Demonstrates error handling: raises ``ValueError`` when dividing by zero.

    Args:
        x: Numerator.
        y: Denominator.

    Returns:
        The quotient of ``x`` divided by ``y``.

    Raises:
        ValueError: If ``y`` is zero.
    """
    if y == 0:
        raise ValueError("division by zero")
    return x / y
