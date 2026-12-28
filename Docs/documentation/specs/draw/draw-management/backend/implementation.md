# Backend Implementation

## Overview

The draw backend implementation uses a modular architecture with dependency injection to enable algorithm interchangeability.

## Key Components

- **DrawService**: Main service handling draw operations
- **DrawAlgorithmInterface**: Abstract base class for draw algorithms
- **MockDrawAlgorithm**: Development/testing algorithm
- **RealDrawAlgorithm**: Production algorithm (to be implemented)

## Architecture Details

- [Dependency Injection Pattern](dependency-injection.md) - How algorithms are injected into services
- [Data Model](data-model.md) - Database schema and JSON structures

## Implementation Files

- `app/features/tombola/draw/domain/draw_model.py` - DrawResult model
- `app/features/tombola/draw/domain/draw_service.py` - Main draw service
- `app/features/tombola/draw/domain/draw_algorithm.py` - Algorithm interface and mock implementation
- `app/features/tombola/draw/api/draw_routes.py` - API endpoints
- `app/features/tombola/draw/api/api_models.py` - API request/response models
