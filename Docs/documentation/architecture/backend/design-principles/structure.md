# Backend Structure

This document explains the modular backend layout and layers for AdventskalenderTombola.

## Core principle

- Keep layers separated: routes (HTTP) → services (business) → models (data) → utils (helpers).
- Keep each component minimal and focused on one responsibility.

## Repository structure

```text
App/Backend/
├── app/
│   ├── __init__.py
│   ├── config/
│   ├── models/
│   ├── services/
│   ├── api_models/
│   ├── routes/
│   └── utils/
├── migrations/
├── tests/
├── app.py
├── requirements.txt
└── .env.example
```

## Layer summaries

### Models

- ORM models, schema and relationships.
- No application flow logic here.
- Includes user, token blacklist, customer, donator, year context.

### Services

- Business operations and transactions.
- Isolated from HTTP request format.
- Exposed as methods for routes to call.

### API Models

- Flask-RESTX models for request/response payloads.
- Schemas for Swagger/OpenAPI generation.

### Routes

- Flask-RESTX resource classes only.
- Validate input, call services, return responses.

### Utils

- Pure helper functions, no side effects.
- Shared validation and security helpers.
