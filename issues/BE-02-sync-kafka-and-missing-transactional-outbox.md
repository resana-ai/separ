# Issue BE-02: Synchronous Kafka Client & Missing Transactional Outbox Pattern

**Category:** Event Architecture / Data Consistency  
**Severity:** **High**  
**Affected Component:** `apps/api/src/events.py`, `apps/api/src/services/cases.py`  
**Handbook Reference:** §3, §6.7; Specification §4, §9  

---

## 1. Problem Description

Currently, `apps/api/src/events.py` manages event delivery using `confluent-kafka` with synchronous blocking calls:

```python
def publish_event(topic: str, event_type: str, data: dict):
    payload = json.dumps({"type": event_type, "data": data})
    producer = get_kafka_producer()
    if producer is None:
        logger.info(f"[MockEventBus] Topic: {topic}...")
        return
    producer.produce(topic, payload.encode("utf-8"), callback=delivery_report)
    producer.poll(0)
```

In `apps/api/src/services/cases.py` (lines 89–94):
```python
# Emit Kafka Event for event-driven workers
publish_event(
    topic="separ.events",
    event_type="core.file.scanned",
    data={"document_id": str(doc.id), ...}
)
```

## 2. Why This Violates Resana Architectural Standards

1. **Synchronous vs. Asyncio Stack (§3, §6.7):**
   The Resana standard mandates **Python 3.14 async I/O** with `aiokafka`. The synchronous `confluent_kafka.Producer` blocks the asyncio event loop during network stalls or broker unavailability.

2. **Dual-Write Hazard & Lack of Outbox Pattern (§6.7):**
   Events are published directly from HTTP request handlers after database commits. If the Kafka broker is temporarily unreachable or the container crashes between the DB commit and `publish_event`, the database reflects the uploaded document, but the review worker never receives the event.

3. **CloudEvents Standard Compliance (§6.7):**
   Handbook §6.7 requires events to be published in strict CloudEvents format with headers:
   `headers=[("content-type", b"application/cloudevents+json")]`
   and data containing entity identifiers only, never raw PII.

4. **Missing Idempotent Consumer Protection:**
   There is no `processed_events` table tracking consumed `event_id`s, leaving workers vulnerable to duplicate processing.

## 3. Remediation Strategy

1. **Implement `OutboxEvent` ORM Model:**
   Persist outbound events within the same database transaction as business entities:
   ```python
   class OutboxEvent(Base):
       __tablename__ = "outbox"
       id: Mapped[str] = mapped_column(primary_key=True)
       topic: Mapped[str]
       key: Mapped[str]
       payload: Mapped[bytes]
       created_at: Mapped[datetime] = mapped_column(server_default=func.now())
       published_at: Mapped[datetime | None]
   ```
2. **Implement Background Outbox Relay:**
   Deploy a lightweight async relay loop utilizing `aiokafka.AIOKafkaProducer` to read unpublished events using `SELECT ... FOR UPDATE SKIP LOCKED` and transmit them with CloudEvents metadata.
3. **Add `processed_events` Table:**
   Record incoming event IDs to guarantee idempotent consumption:
   `INSERT INTO processed_events (event_id, processed_at) VALUES (:id, NOW()) ON CONFLICT DO NOTHING;`
