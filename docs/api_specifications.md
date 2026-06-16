# REST API Specifications

This document defines the HTTP API contracts for the core services in the **AI Commerce Platform**. All request and response bodies are formatted in JSON.

---

## 1. User Service (`/api/v1/auth`)

### POST `/register`
Registers a new user profile.
* **Request Body**:
  ```json
  {
    "email": "customer@example.com",
    "password": "StrongPassword123!",
    "first_name": "Jane",
    "last_name": "Doe"
  }
  ```
* **Response (201 Created)**:
  ```json
  {
    "id": "usr_9028304820",
    "email": "customer@example.com",
    "role": "Customer",
    "created_at": "2026-06-16T18:00:00Z"
  }
  ```

### POST `/login`
Authenticates a user and issues tokens.
* **Request Body**:
  ```json
  {
    "email": "customer@example.com",
    "password": "StrongPassword123!"
  }
  ```
* **Response (200 OK)**:
  ```json
  {
    "access_token": "eyJhbGciOi...",
    "refresh_token": "eyJhbGciOi...",
    "token_type": "bearer",
    "expires_in": 900
  }
  ```

### POST `/refresh`
Refreshes an expired access token.
* **Headers**: `Authorization: Bearer <refresh_token>`
* **Response (200 OK)**:
  ```json
  {
    "access_token": "eyJhbGciOi...",
    "token_type": "bearer",
    "expires_in": 900
  }
  ```

---

## 2. Product Service (`/api/v1/products`)

### GET `/products` (Search and List)
Retrieves a paginated list of products. Note that in a production setup, this endpoint is intercepted or proxied to the **Search Service** for faster indexed results.
* **Query Parameters**:
  - `page`: default `1`
  - `limit`: default `20`
  - `category`: optional string
  - `search`: optional string
  - `min_price` / `max_price`: optional floats
  - `sort_by`: optional (`price_asc`, `price_desc`, `rating_desc`)
* **Response (200 OK)**:
  ```json
  {
    "items": [
      {
        "id": "prod_10283",
        "title": "Machine Learning Laptop",
        "price": 1199.99,
        "category": "Electronics",
        "average_rating": 4.8,
        "images": ["https://s3.amazonaws.com/..."]
      }
    ],
    "total": 128,
    "page": 1,
    "limit": 20
  }
  ```

### POST `/products` (Sellers & Admins Only)
Creates a new product catalog listing.
* **Headers**: `Authorization: Bearer <access_token>`
* **Request Body**:
  ```json
  {
    "title": "Machine Learning Laptop",
    "description": "High-performance laptop...",
    "price": 1199.99,
    "category": "Electronics",
    "variants": [
      {
        "sku": "ML-LAP-16GB",
        "name": "16GB RAM, 512GB SSD",
        "price_modifier": 0.00,
        "stock": 50
      }
    ]
  }
  ```
* **Response (201 Created)**:
  ```json
  {
    "id": "prod_10283",
    "title": "Machine Learning Laptop",
    "variants": [
      {
        "id": "var_99218",
        "sku": "ML-LAP-16GB",
        "stock": 50
      }
    ],
    "created_at": "2026-06-16T18:00:00Z"
  }
  ```

---

## 3. Cart Service (`/api/v1/cart`)

### GET `/`
Retrieves the active user's shopping cart.
* **Headers**: `Authorization: Bearer <access_token>`
* **Response (200 OK)**:
  ```json
  {
    "items": [
      {
        "product_id": "prod_10283",
        "sku": "ML-LAP-16GB",
        "quantity": 1,
        "title": "Machine Learning Laptop",
        "price": 1199.99
      }
    ],
    "total_price": 1199.99
  }
  ```

### POST `/items`
Adds an item to the shopping cart.
* **Headers**: `Authorization: Bearer <access_token>`
* **Request Body**:
  ```json
  {
    "product_id": "prod_10283",
    "sku": "ML-LAP-16GB",
    "quantity": 1
  }
  ```
* **Response (200 OK)**: (Returns current cart state)

---

## 4. Order Service (`/api/v1/orders`)

### POST `/`
Places a new order based on current cart contents.
* **Headers**: `Authorization: Bearer <access_token>`
* **Request Body**:
  ```json
  {
    "shipping_address": {
      "street": "123 AI Boulevard",
      "city": "San Francisco",
      "state": "CA",
      "zip": "94107"
    },
    "billing_address": {
      "street": "123 AI Boulevard",
      "city": "San Francisco",
      "state": "CA",
      "zip": "94107"
    }
  }
  ```
* **Response (201 Created)**:
  ```json
  {
    "id": "ord_8829381029",
    "status": "CREATED",
    "total_amount": 1199.99,
    "created_at": "2026-06-16T18:00:00Z"
  }
  ```

---

## 5. AI Assistant Service (`/api/v1/assistant`)

### POST `/chat`
Submits a message to the AI Shopping Assistant.
* **Headers**: `Authorization: Bearer <access_token>`
* **Request Body**:
  ```json
  {
    "message": "I need a laptop under $1200 for machine learning."
  }
  ```
* **Response (200 OK)**:
  ```json
  {
    "reply": "Here are the best laptops under $1200 suitable for machine learning: \n1. **Machine Learning Laptop (16GB RAM)** - $1199.99\n...",
    "suggested_products": [
      {
        "id": "prod_10283",
        "title": "Machine Learning Laptop",
        "price": 1199.99,
        "rating": 4.8
      }
    ]
  }
  ```
