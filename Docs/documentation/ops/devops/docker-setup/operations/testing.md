# Testing in Docker

## 🧪 Testing in Docker

### Backend Tests

```bash
# Terminal 1: Start services
docker compose up -d

# Terminal 2: Run tests in container
docker exec advent-backend python -m pytest tests/ -v
```

### Frontend Tests

```bash
docker exec advent-frontend npm test
```
