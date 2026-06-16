# System Architecture & C4 Diagrams

This document outlines the high-level architecture and system components of the **AI Commerce Platform**.

---

## 1. System Context Diagram (C4 Level 1)

The System Context diagram shows the boundaries of the AI Commerce Platform and how users and external systems interact with it.

```mermaid
graph TD
    %% Users
    Customer["👤 Customer<br/>(Places orders, browsing, AI chat)"]
    Admin["👤 Admin<br/>(Manages catalog, system configurations)"]
    Seller["👤 Seller<br/>(Manages inventory, generates content)"]

    %% Core System
    System["📦 AI Commerce Platform<br/>(Event-Driven, Microservices, AI Capabilities)"]

    %% External Systems
    Stripe["💳 Stripe Payment Gateway<br/>(Payment Authorization/Refunds)"]
    SMTP["📧 Email/SMS Provider<br/>(Send notifications)"]
    LLM["🤖 LLM Provider (OpenAI/Claude)<br/>(AI Content & Shopping Assistant)"]

    %% Relationships
    Customer -->|Uses web/mobile app| System
    Admin -->|Uses admin dashboard| System
    Seller -->|Uses seller portal| System

    System -->|Processes payments| Stripe
    System -->|Sends email/SMS| SMTP
    System -->|Queries LLM API| LLM
```

---

## 2. Container Diagram (C4 Level 2)

The Container diagram shows the high-level services (containers), databases, and message brokers within the platform, and their protocols.

```mermaid
graph TB
    subgraph Clients
        web["Web / Mobile App"]
    end

    subgraph "API Gateway & Router"
        gateway["API Gateway<br/>(FastAPI / Reverse Proxy)<br/>[RBAC, Rate Limiting, JWT Auth]"]
    end

    subgraph "Microservices Cluster"
        user["User Service<br/>(Auth & Profile)<br/>[Python/FastAPI]"]
        product["Product Service<br/>(Catalog & Reviews)<br/>[Python/FastAPI]"]
        cart["Cart Service<br/>(Shopping Cart)<br/>[Python/FastAPI]"]
        order["Order Service<br/>(Order Processing)<br/>[Python/FastAPI]"]
        inventory["Inventory Service<br/>(Stock Management)<br/>[Python/FastAPI]"]
        payment["Payment Service<br/>(Stripe Integration)<br/>[Python/FastAPI]"]
        search["Search Service<br/>(Catalog Discovery)<br/>[Python/FastAPI]"]
        notification["Notification Service<br/>(Dispatches Alert)<br/>[Python/FastAPI]"]
        recommendation["Recommendation Service<br/>(AI & Personalization)<br/>[Python/FastAPI]"]
        ai["AI Assistant Service<br/>(LangGraph Agent)<br/>[Python/FastAPI]"]
    end

    subgraph "Databases & Caches"
        user_db[("PostgreSQL<br/>(Users)")]
        prod_db[("PostgreSQL<br/>(Products & Reviews)")]
        order_db[("PostgreSQL<br/>(Orders & Outbox)")]
        inv_db[("PostgreSQL<br/>(Inventory)")]
        cart_cache[("Redis<br/>(Cart Cache)")]
        search_db[("OpenSearch<br/>(Read Models)")]
        qdrant[("Qdrant Vector DB<br/>(Embeddings)")]
    end

    subgraph "Event Backbone"
        kafka{{"Apache Kafka<br/>(Event Streaming)"}}
    end

    %% Client Routing
    web -->|HTTPS / JSON| gateway

    %% Gateway Routing
    gateway -->|HTTP| user
    gateway -->|HTTP| product
    gateway -->|HTTP| cart
    gateway -->|HTTP| order
    gateway -->|HTTP| search
    gateway -->|HTTP| ai

    %% Database Connections
    user --> user_db
    product --> prod_db
    order --> order_db
    inventory --> inv_db
    cart --> cart_cache
    search --> search_db
    ai --> qdrant
    recommendation --> qdrant

    %% Kafka Events (Publish/Subscribe)
    user -.->|Publishes UserRegistered| kafka
    product -.->|Publishes ProductCreated/Updated| kafka
    cart -.->|Publishes CartUpdated| kafka
    order -.->|Publishes OrderCreated/Confirmed/Cancelled| kafka
    inventory -.->|Publishes InventoryReserved/Released/Low| kafka
    payment -.->|Publishes PaymentInitiated/Succeeded/Failed| kafka

    %% Kafka Consumers
    kafka -.->|Consumes ProductCreated/Updated| search
    kafka -.->|Consumes OrderCreated/Cancelled| inventory
    kafka -.->|Consumes InventoryReserved/Released| payment
    kafka -.->|Consumes OrderConfirmed/PaymentFailed| notification
    kafka -.->|Consumes UserRegistered/OrderConfirmed| recommendation

    %% Service to Service integrations
    ai -->|HTTP| search
    payment -->|HTTPS| Stripe["Stripe API"]
    notification -->|SMTP/API| SMTP["Email/SMS Gateway"]
    ai -->|HTTPS| LLM["OpenAI / Claude API"]
```

---

## 3. Microservice Architectural Details

### Clean Architecture Layout per Service
Each microservice is structured following **Domain-Driven Design (DDD)** and **Clean Architecture** patterns:

```
src/
├── domain/             # Enterprise business rules (Entities, Value Objects, Domain Events)
├── application/        # Application business rules (Use cases, Command/Query Handlers, Interfaces)
├── infrastructure/     # Frameworks, database models, repositories, Kafka publishers, external API clients
└── presentation/       # FastAPI endpoints, request/response models, middleware
```

### Authentication & Authorization (RBAC)
- **Authentication**: JWT access tokens (short-lived, 15m) and refresh tokens (long-lived, 7d).
- **Authorization**: Role-Based Access Control (RBAC) scopes:
  - `Customer`: Browsing, ordering, cart actions, profile modification, AI assistant.
  - `Seller`: Add/Update/Delete their own products, view sales reports, use product content generator.
  - `Admin`: Full system access, catalog curation, system dashboards.
