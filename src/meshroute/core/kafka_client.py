import json
from collections.abc import AsyncGenerator
from typing import Any

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from meshroute.core.config import get_settings

_producer: AIOKafkaProducer | None = None


async def get_producer() -> AIOKafkaProducer:
    global _producer
    if _producer is None:
        settings = get_settings()
        _producer = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            compression_type="lz4",
            acks="all",
        )
        await _producer.start()
    return _producer


async def close_producer() -> None:
    global _producer
    if _producer is not None:
        await _producer.stop()
        _producer = None


async def publish(topic: str, payload: dict[str, Any], key: str | None = None) -> None:
    producer = await get_producer()
    key_bytes = key.encode("utf-8") if key else None
    await producer.send_and_wait(topic, value=payload, key=key_bytes)


async def consume(
    topics: list[str],
    group_id: str | None = None,
) -> AsyncGenerator[dict[str, Any], None]:
    settings = get_settings()
    consumer = AIOKafkaConsumer(
        *topics,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=group_id or settings.kafka_consumer_group,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="latest",
        enable_auto_commit=True,
    )
    await consumer.start()
    try:
        async for msg in consumer:
            yield msg.value
    finally:
        await consumer.stop()


# Kafka topic registry
class Topics:
    PACKAGE_CREATED = "meshroute.packages.created"
    PACKAGE_ASSIGNED = "meshroute.packages.assigned"
    PACKAGE_DELIVERED = "meshroute.packages.delivered"
    VEHICLE_BID = "meshroute.vehicles.bid"
    VEHICLE_POSITION = "meshroute.vehicles.position"
    HUB_CONGESTION = "meshroute.hubs.congestion"
    ORACLE_TRAFFIC = "meshroute.oracle.traffic"
    ORACLE_WEATHER = "meshroute.oracle.weather"
    NEGOTIATION_RESULT = "meshroute.negotiation.result"
