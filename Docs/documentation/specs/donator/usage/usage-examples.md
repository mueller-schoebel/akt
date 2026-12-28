# Usage Examples

## 🚀 Usage Examples

### Backend Usage (Python)

```python
# Create donator
donator = DonatorService.create_donator(
    name="Max Mustermann",
    street="Musterstraße",
    house_number="123",
    city="Musterstadt",
    postal_code="12345",
    phone="+49 123 456789",
    email="max@example.com"
)

# Get all donators
donators = DonatorService.get_all_donators()

# Update donator
updated = DonatorService.update_donator(
    donator_id=1,
    email="new@example.com"
)

# Delete donator
success = DonatorService.delete_donator(1)
```

### Frontend Usage (TypeScript)

```typescript
import { DonatorList } from '@components';

// In a React component
function AdminDashboard() {
  return (
    <div>
      <h1>Spenderverwaltung</h1>
      <DonatorList />
    </div>
  );
}

// Direct service usage
import { donatorService } from '@services';

// Create
const donator = await donatorService.createDonator({
  name: "Max Mustermann",
  street: "Musterstraße",
  house_number: "123",
  city: "Musterstadt",
  postal_code: "12345"
});

// Get all
const response = await donatorService.getAllDonators();
const donators = response.donators;

// Update
const updated = await donatorService.updateDonator(1, {
  email: "new@example.com"
});

// Delete
await donatorService.deleteDonator(1);
```

## 📝 Migration Notes

If adding to existing database:

```python
# Create migration
flask db revision -m "add_donators_table"

# Apply migration
flask db upgrade

# Rollback if needed
flask db downgrade
```

## 📞 Support

For questions or issues:

1. Review documentation in Docs folder
2. Check Swagger UI at `/apidocs`
3. Review backend logs
4. Check browser console for frontend errors
5. Verify JWT token is valid
