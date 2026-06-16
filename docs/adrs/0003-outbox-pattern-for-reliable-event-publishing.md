# ADR 0003: Outbox Pattern for Reliable Event Publishing

## Status
Approved

## Context
When a microservice changes its local state (e.g., `order-service` writes an order to PostgreSQL), it must publish a corresponding event to Apache Kafka (e.g., `OrderCreated`).
If we update the database and then publish the event over the network:
1. The database transaction completes, but the Kafka publish fails (network issue, broker down). The system becomes inconsistent.
2. The Kafka publish completes, but the database transaction rollbacks. The system is now inconsistent.

We need a way to ensure that database updates and event publishing happen atomically.

## Decision
We will implement the **Transactional Outbox Pattern**.
- Every service that publishes events will include an `outbox_events` table in its local database schema.
- When performing a state change, the database transaction will write the entity update AND insert a record into the `outbox_events` table within the same ACID transaction.
- A background worker thread inside the service (or a lightweight sidecar CDC tool like Debezium, but for simplicity of local deployment we will use a background publisher polling loop/listener) will read the `outbox_events` table, publish the events to Apache Kafka, and mark them as `processed` (or delete them) upon successful Kafka acknowledgement.
- Consumers will be designed to be **idempotent**, as this guarantees **at-least-once** event delivery, meaning duplicate events can occur if a publisher crashes before marking an event as processed.

## Outbox Schema Design
```sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    aggregate_type VARCHAR(255) NOT NULL,
    aggregate_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(255) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    processed BOOLEAN DEFAULT FALSE,
    processed_at TIMESTAMP WITH TIME ZONE
);
```

## Consequences
### Positive
- **Guaranteed At-Least-Once Delivery**: No events are lost if the message broker is temporarily unavailable.
- **No Distributed Transactions (2PC)**: Keeps transactions local to each service's database, preserving scalability.
- **High Consistency**: Event publication is directly tied to the database transaction lifecycle.

### Negative
- **Potential Duplicates**: Consumers must implement idempotency (using unique `event_id` or business transaction keys) since the publisher can deliver the same message twice.
- **Database Overhead**: Requires additional writes/reads/deletes on the local database for every event published.
