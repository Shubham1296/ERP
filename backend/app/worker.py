"""RabbitMQ consumer: sends queued e-mails.  Run:  python -m app.worker

Delivery is at-least-once: a message is acked only after the e-mail was handed to the SMTP
server. Failures are re-queued with a retry counter and parked in `email.failed` after 5 tries.
"""
import json
import logging
import smtplib
import time
from email.message import EmailMessage

import pika

from app.config import settings
from app.queue import EMAIL_QUEUE

log = logging.getLogger("erp.worker")
MAX_ATTEMPTS = 5
FAILED_QUEUE = "email.failed"


def render(payload: dict) -> EmailMessage:
    if payload.get("template") != "password_reset":
        raise ValueError(f"unknown template {payload.get('template')!r}")
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, payload["to"], "Reset your password"
    msg.set_content(
        f"Hi {payload['name']},\n\nUse the link below to choose a new password "
        f"(valid for {payload['expires_minutes']} minutes):\n\n{payload['link']}\n\n"
        "If you didn't request this, you can ignore this e-mail."
    )
    return msg


def send(msg: EmailMessage) -> None:
    if not settings.smtp_host:
        log.info("SMTP_HOST not set - e-mail not sent. To=%s\n%s", msg["To"], msg.get_content())
        return
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.send_message(msg)


def handle(channel, method, properties, body) -> None:
    payload = json.loads(body)
    try:
        send(render(payload))
        log.info("E-mail %r sent to %s", payload.get("template"), payload.get("to"))
    except Exception:
        attempt = payload.get("attempt", 0) + 1
        log.exception("E-mail attempt %d/%d failed", attempt, MAX_ATTEMPTS)
        payload["attempt"] = attempt
        target = EMAIL_QUEUE if attempt < MAX_ATTEMPTS else FAILED_QUEUE
        time.sleep(min(2**attempt, 30))  # crude back-off; fine for a single consumer
        channel.basic_publish(
            "", target, json.dumps(payload).encode(),
            pika.BasicProperties(delivery_mode=pika.DeliveryMode.Persistent, content_type="application/json"),
        )
    channel.basic_ack(method.delivery_tag)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    while True:  # reconnect forever if the broker restarts
        try:
            conn = pika.BlockingConnection(pika.URLParameters(settings.rabbitmq_url))
            channel = conn.channel()
            for q in (EMAIL_QUEUE, FAILED_QUEUE):
                channel.queue_declare(queue=q, durable=True)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(EMAIL_QUEUE, handle)
            log.info("Worker waiting for messages on %r", EMAIL_QUEUE)
            channel.start_consuming()
        except pika.exceptions.AMQPConnectionError:
            log.warning("RabbitMQ unavailable, retrying in 3s")
            time.sleep(3)


if __name__ == "__main__":
    main()
