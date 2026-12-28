# Customer Management Usage Examples

## 📝 Usage Examples

### Create Customer with Winning Numbers

```bash
curl -X POST http://localhost:5000/api/customers \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "Max",
    "last_name": "Mustermann",
    "street": "Musterstraße 1",
    "city": "Musterstadt",
    "postal_code": "12345",
    "notes": "Stammkunde",
    "winning_numbers": [
      {"number": 123, "year": 2024}
    ]
  }'
```

### Search Customers

```bash
curl -X GET "http://localhost:5000/api/customers?search=Max&page=1&per_page=10" \
  -H "Authorization: Bearer <token>"
```

### Find Customer by Winning Number

```bash
curl -X GET "http://localhost:5000/api/customers/winning-numbers/search?number=123&year=2024" \
  -H "Authorization: Bearer <token>"
```

### Get All Winning Numbers for 2024

```bash
curl -X GET "http://localhost:5000/api/customers/winning-numbers/year/2024" \
  -H "Authorization: Bearer <token>"
```
