"""Thin RabbitMQ publisher. Publishing never raises: callers decide what a failure means."""
import json
import logging

import pika

from app.config import settings

log = logging.getLogger("erp.queue")

EMAIL_QUEUE = "email"


def publish(queue: str, payload: dict) -> bool:
    """Publish a persistent JSON message to a durable queue. Returns False if the broker is unreachable."""
    try:
        params = pika.URLParameters(settings.rabbitmq_url)
        params.socket_timeout = 3
        params.connection_attempts = 2
        params.retry_delay = 1
        with pika.BlockingConnection(params) as conn:
            channel = conn.channel()
            channel.queue_declare(queue=queue, durable=True)
            channel.basic_publish(
                exchange="",
                routing_key=queue,
                body=json.dumps(payload).encode(),
                properties=pika.BasicProperties(delivery_mode=pika.DeliveryMode.Persistent, content_type="application/json"),
            )
        return True
    except Exception:  # broker down, DNS failure, ...
        log.exception("Failed to publish to queue %r", queue)
        return False
