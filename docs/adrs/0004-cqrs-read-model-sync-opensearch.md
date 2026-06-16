# ADR 0004: CQRS & Read-Model Synchronization via OpenSearch

## Status
Approved

## Context
E-commerce search requires fast full-text searching, autocomplete, sorting, and faceted search (filtering by category, price range, ratings, availability, and seller).
The primary data store for products is PostgreSQL, which supports ACID transactions but is not optimized for complex search operations across millions of records. Directly querying PostgreSQL for faceted search puts heavy load on the transactional database and degrades the performance of critical writes (e.g., checkout).

## Decision
We will implement the **Command Query Responsibility Segregation (CQRS) Pattern** for product discovery.
- **Write Path (Command)**: The `product-service` handles all product creations, updates, and reviews, using PostgreSQL as the source of truth. It publishes events like `ProductCreated`, `ProductUpdated`, and `ReviewCreated` to Kafka.
- **Read Path (Query)**: The `search-service` exposes endpoints for querying and searching. It uses **OpenSearch** as its read-only data store.
- **Sync Mechanism**: The `search-service` runs an asynchronous event consumer that listens to the `product` topics in Kafka, processes the changes, and indexes/updates the documents in OpenSearch.
- **Caching**: Frequently queried catalog operations are cached in **Redis** within the `product-service` and `search-service` layers to further reduce latency.

## Consequences
### Positive
- **Highly Optimized Read/Write Scales**: Writes to the catalog and reads (searches) can scale independently. OpenSearch is extremely efficient for indexing and searching text documents.
- **Rich Search Features**: Out-of-the-box support for fuzzy search, synonym matching, rating aggregations, and price-facet bucketing.
- **Resilience**: If OpenSearch is down, the product catalog writes still work. Events accumulate in Kafka and will sync once OpenSearch is back online.

### Negative
- **Eventual Consistency**: There will be a short delay (sub-second under normal load) between a seller updating a product and it appearing in the search results.
- **Data Duplication**: Product details are stored in both PostgreSQL and OpenSearch.
- **Complexity**: Requires keeping schemas aligned between the relational write database and the document search database.
