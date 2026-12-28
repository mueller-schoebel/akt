# Testing

## Running Tests Locally

### Backend Tests

```bash
cd App/Backend

# All draw tests
pytest tests/test_draw_service.py tests/test_draw_routes.py -v

# With coverage
pytest tests/test_draw_service.py tests/test_draw_routes.py --cov=app.services.draw_service --cov=app.routes.draw_routes -v

# Quick test
pytest tests/test_draw_service.py -v -k "test_draw_executes_successfully"
```

### Manual API Tests (with curl)

```bash
# 1. Login as admin
TOKEN=$(curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"YOUR_PASSWORD"}' \
  | jq -r '.access_token')

# 2. Execute draw
curl -X POST http://localhost:5000/api/draws/2025 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"force": false}'

# 3. Get latest draw
curl -X GET http://localhost:5000/api/draws/2025/latest \
  -H "Authorization: Bearer $TOKEN"

# 4. Get all draws
curl -X GET http://localhost:5000/api/draws/2025/all \
  -H "Authorization: Bearer $TOKEN"
```

## Test Coverage

### Unit Tests

- Draw service functionality
- Algorithm interface compliance
- Mock algorithm behavior
- Error handling scenarios

### Integration Tests

- API endpoint responses
- Authentication and authorization
- Database operations
- Service layer integration

### Algorithm Tests

- Distribution constraints
- Customer win limits
- Date range validation
- Block item handling
