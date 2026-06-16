# Kafka Event Flow and Schemas

This document defines the schemas and interactions of the event-driven backbone of the AI Commerce Platform.

---

## 1. Saga Event Flow (Sequence Diagram)

This sequence diagram displays the step-by-step choreography-based Saga workflow during a successful order placement and fulfillment.

```mermaid
sequenceDiagram
    autonumber
    actor Customer as 👤 Customer
    participant Gateway as 🖥️ API Gateway
    participant Order as 📦 Order Service
    participant Inventory as 🗄️ Inventory Service
    participant Payment as 💳 Payment Service
    participant Notify as 📧 Notification Service
    participant Kafka as 📨 Apache Kafka

    Customer->>Gateway: POST /orders (Place Order)
    Gateway->>Order: Create Order (Status: CREATED)
    Order-->>Gateway: Return Order Details & ID
    Order->>Kafka: Publish "OrderCreated" Event
    Note over Kafka: Topic: order-events
    
    Kafka->>Inventory: Consume "OrderCreated"
    Inventory->>Inventory: Verify and Reserve Stock
    Inventory->>Kafka: Publish "InventoryReserved" Event
    Note over Kafka: Topic: inventory-events

    Kafka->>Payment: Consume "InventoryReserved"
    Payment->>Payment: Authorize and Capture Payment (Stripe)
    Payment->>Kafka: Publish "PaymentSucceeded" Event
    Note over Kafka: Topic: payment-events

    Kafka->>Order: Consume "PaymentSucceeded"
    Order->>Order: Update Order Status to PAID/CONFIRMED
    Order->>Kafka: Publish "OrderConfirmed" Event
    Note over Kafka: Topic: order-events

    Kafka->>Notify: Consume "OrderConfirmed"
    Notify->>Customer: Send Confirmation Email/SMS
```

---

## 2. Event Schema Definitions

Every Kafka event shares a envelope structure:
```json
{
  "event_id": "uuid",
  "event_type": "string",
  "correlation_id": "uuid",
  "timestamp": "iso8601-datetime",
  "data": {}
}
```

### Event: `UserRegistered`
* **Topic**: `user-events`
* **Data Payload**:
```json
{
  "user_id": "usr_9028304820",
  "email": "customer@example.com",
  "first_name": "Jane",
  "last_name": "Doe",
  "role": "Customer"
}
```

### Event: `ProductCreated` / `ProductUpdated`
* **Topic**: `product-events`
* **Data Payload**:
```json
{
  "product_id": "prod_10283",
  "seller_id": "usr_77611",
  "title": "Machine Learning Laptop",
  "description": "High-performance laptop with GPU...",
  "price": 1199.99,
  "category": "Electronics",
  "variants": [
    {"sku": "ML-LAP-16GB", "price_modifier": 0.0, "stock": 50},
    {"sku": "ML-LAP-32GB", "price_modifier": 200.0, "stock": 25}
  ],
  "status": "active"
}
```

### Event: `CartUpdated`
* **Topic**: `cart-events`
* **Data Payload**:
```json
{
  "user_id": "usr_9028304820",
  "items": [
    {"product_id": "prod_10283", "sku": "ML-LAP-32GB", "quantity": 1}
  ],
  "updated_at": "2026-06-16T18:00:00Z"
}
```

### Event: `OrderCreated`
* **Topic**: `order-events`
* **Data Payload**:
```json
{
  "order_id": "ord_8829381029",
  "user_id": "usr_9028304820",
  "items": [
    {"product_id": "prod_10283", "sku": "ML-LAP-32GB", "quantity": 1, "price": 1399.99}
  ],
  "total_amount": 1399.99,
  "shipping_address": {
    "street": "123 AI Boulevard",
    "city": "San Francisco",
    "state": "CA",
    "zip": "94107"
  }
}
```

### Event: `InventoryReserved` / `InventoryReleased`
* **Topic**: `inventory-events`
* **Data Payload**:
```json
{
  "order_id": "ord_8829381029",
  "items": [
    {"sku": "ML-LAP-32GB", "quantity": 1}
  ],
  "reserved_at": "2026-06-16T18:00:05Z"
}
```

### Event: `PaymentSucceeded` / `PaymentFailed`
* **Topic**: `payment-events`
* **Data Payload**:
```json
{
  "payment_id": "pay_9928318",
  "order_id": "ord_8829381029",
  "amount": 1399.99,
  "provider": "Stripe",
  "transaction_id": "ch_3Mv8X2LkdIwHu7ix",
  "error_message": null
}
```

### Event: `ReviewCreated`
* **Topic**: `review-events`
* **Data Payload**:
```json
{
  "review_id": "rev_771829",
  "product_id": "prod_10283",
  "user_id": "usr_9028304820",
  "rating": 5,
  "comment": "Excellent performance for PyTorch tasks. Stays cool under heavy load."
}
```
