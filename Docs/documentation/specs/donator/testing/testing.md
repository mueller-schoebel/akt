# Testing

## ✅ Testing Checklist

### Backend Tests

- [ ] Unit tests for DonatorService
- [ ] Integration tests for API endpoints
- [ ] Validation tests (email, phone)
- [ ] Authorization tests (@login_required)
- [ ] Database constraint tests

### Frontend Tests

- [ ] Component rendering tests
- [ ] Form validation tests
- [ ] API integration tests
- [ ] Search/filter functionality tests
- [ ] Modal open/close tests
- [ ] CRUD operation tests

## 🧪 Testing Guidelines

### Backend Testing

**Unit Tests:**

```python
# tests/test_donator_service.py
def test_create_donator_valid_data():
    # Test valid donator creation
    pass

def test_create_donator_invalid_email():
    # Test email validation
    pass
```

**Integration Tests:**

```python
# tests/test_donator_routes.py
def test_get_donators_requires_auth():
    # Test authentication requirement
    pass

def test_create_donator_success():
    # Test successful creation via API
    pass
```

### Frontend Testing

**Component Tests:**

```typescript
// DonatorList.test.tsx
import { render, screen, waitFor } from '@testing-library/react';
import DonatorList from './DonatorList';
import donatorService from '../services/donatorService';

jest.mock('../services/donatorService');

test('renders donator list', async () => {
  const mockDonators = [
    {
      id: 1,
      name: 'Test Donator',
      street: 'Teststraße',
      house_number: '1',
      city: 'Teststadt',
      postal_code: '12345',
      created_at: '2024-01-01T00:00:00Z',
      updated_at: '2024-01-01T00:00:00Z'
    }
  ];

  (donatorService.getAllDonators as jest.Mock).mockResolvedValue({
    donators: mockDonators,
    total: 1
  });

  render(<DonatorList />);

  await waitFor(() => {
    expect(screen.getByText('Test Donator')).toBeInTheDocument();
  });
});
```

**Form Validation Tests:**

```typescript
// DonatorForm.test.tsx
test('validates required name field', async () => {
  // Test form validation
  pass
})

test('validates postal code format', async () => {
  // Test postal code pattern
  pass
})
```
