# ADR 0002: Event-Driven Sagas for Order Fulfillment

## Status
Approved

## Context
When a user places an order, the system must reserve stock in the `inventory-service`, process payment via the `payment-service`, ship the product, and notify the user via the `notification-service`. If payment fails or stock is unavailable, the system must execute compensating transactions (e.g., release reserved stock, cancel the order).
Since this workflow spans multiple databases and microservices, standard database transactions (2PC - Two-Phase Commit) are not viable as they block resources and limit scalability.

## Decision
We will use a **Choreography-based Saga Pattern** using Apache Kafka.
- **Order Flow (Happy Path)**:
  1. `order-service` receives request, creates order in `CREATED` state, and publishes `OrderCreated` event.
  2. `inventory-service` consumes `OrderCreated`, reserves stock, and publishes `InventoryReserved`.
  3. `payment-service` consumes `InventoryReserved` (or `OrderCreated`), processes payment, and publishes `PaymentSucceeded`.
  4. `order-service` consumes `PaymentSucceeded`, updates order status to `PAID`/`CONFIRMED`, and publishes `OrderConfirmed`.
  5. `notification-service` consumes `OrderConfirmed` (and other events) to send emails/SMS to the user.
- **Compensating Flow (e.g., Payment Failure)**:
  1. If `payment-service` processes payment and it fails, it publishes `PaymentFailed`.
  2. `order-service` consumes `PaymentFailed`, changes state to `CANCELLED`, and publishes `OrderCancelled`.
  3. `inventory-service` consumes `OrderCancelled` (or `PaymentFailed`), releases reserved stock, and publishes `InventoryReleased`.

## Consequences
### Positive
- **Decoupled Architecture**: No single service needs to know about the internal APIs of other services. They communicate entirely via asynchronous message passing.
- **High Performance**: Asynchronous event publishing prevents thread-blocking across service boundaries.
- **Resilience**: If a service goes down, the message remains in the Kafka topic and is processed once the service restarts.

### Negative
- **Complexity in Tracking**: Debugging a distributed transaction can be difficult. We will mitigate this by passing a unique `correlation_id` across all events (Distributed Tracing using OpenTelemetry).
- **Eventual Consistency**: The system is eventually consistent. A customer might see "Order Created" before it changes to "Confirmed" or "Cancelled" due to payment failure. This is standard in modern e-commerce (e.g., Amazon).
