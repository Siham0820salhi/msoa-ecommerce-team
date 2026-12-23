"""Publication des événements du service Inventory vers Kafka."""

import json
import logging
import os
import uuid
from datetime import datetime, timezone

from confluent_kafka import Producer

log = logging.getLogger("inventory.events")

_producer = None


def _delivery_report(err, message):
    if err is not None:
        log.error("Échec de livraison Kafka : %s", err)
    else:
        log.info(
            "Événement publié : topic=%s partition=%s",
            message.topic(),
            message.partition(),
        )


def publish(event_type: str, key: str, payload: dict) -> bool:
    """Publie un événement et vérifie sa livraison à Kafka."""
    global _producer

    event = {
        "eventId": str(uuid.uuid4()),
        "eventType": event_type,
        "timestamp": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "source": "inventory",
        "payload": payload,
    }

    try:
        if _producer is None:
            _producer = Producer({
                "bootstrap.servers": os.getenv(
                    "KAFKA_BOOTSTRAP_SERVERS",
                    "localhost:9092",
                )
            })

        _producer.produce(
            "ecommerce.events",
            key=key,
            value=json.dumps(event, ensure_ascii=False),
            callback=_delivery_report,
        )

        remaining = _producer.flush(5)

        if remaining:
            log.error("%s événement(s) Kafka non livré(s)", remaining)
            return False

        return True

    except Exception as exc:
        log.warning("Événement Kafka non publié : %s", exc)
        return False