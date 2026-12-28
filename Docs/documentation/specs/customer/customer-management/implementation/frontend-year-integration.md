# Customer Management Frontend Year Integration

## 🎨 Frontend Implementation

### 1. CustomerList Component

**Location:** `src/screens/CustomerManagementScreen/components/CustomerList/CustomerList.tsx`

> Previously at `src/components/Tabs/Customer/CustomerList.tsx` — moved to screen-based architecture

```tsx
const CustomerList: React.FC = () => {
  const { currentYear } = useYear() // ← Year from context
  const [customers, setCustomers] = useState<Customer[]>([])

  const loadCustomers = async () => {
    try {
      const response = await customerService.getAllCustomers(
        page,
        perPage,
        searchText,
        currentYear // ← Year is passed
      )
      setCustomers(response.customers)
      setTotal(response.total)
    } catch (error) {
      message.error('Fehler beim Laden der Kunden')
    }
  }

  // Reload when year changes
  useEffect(() => {
    loadCustomers()
  }, [currentYear, page, perPage, searchText])

  return (
    <Card title="Käuferverwaltung" extra={`Jahr: ${currentYear}`}>
      <List
        dataSource={customers}
        renderItem={(customer) => <CustomerItem customer={customer} year={currentYear} />}
      />
    </Card>
  )
}
```

**Key Features:**

- `useYear()` hook for access to current year
- `useEffect` with `currentYear` as dependency → automatic reload
- Year displayed in card header

### 2. WinningNumberForm Component

**Location:** `src/screens/CustomerManagementScreen/components/WinningNumberForm/WinningNumberForm.tsx`

> Previously at `src/components/Tabs/Customer/WinningNumberForm.tsx` — moved to screen-based architecture

```tsx
const WinningNumberForm: React.FC<WinningNumberFormProps> = ({ customerId }) => {
  const { currentYear } = useYear() // ← Year from context

  return (
    <Form
      initialValues={{
        year: currentYear, // ← Automatically pre-filled
        number: undefined,
      }}
      onFinish={handleSubmit}
    >
      <Form.Item name="year" label="Jahr" rules={[{ required: true }]}>
        <InputNumber
          disabled // Year is pre-filled and cannot be changed
          style={{ width: '100%' }}
        />
      </Form.Item>

      <Form.Item name="number" label="Gewinnzahl" rules={[{ required: true }]}>
        <InputNumber min={1} placeholder="Gewinnzahl eingeben" style={{ width: '100%' }} />
      </Form.Item>

      <Button type="primary" htmlType="submit">
        Hinzufügen
      </Button>
    </Form>
  )
}
```

**Key Features:**

- Year field pre-filled with `currentYear`
- Year field is `disabled` (cannot be changed)
- User only needs to enter the winning number

### 3. Customer Service

**File:** `src/services/customerService.ts`

```typescript
async getAllCustomers(
  page: number = 1,
  perPage: number = 50,
  search?: string,
  year?: number  // ← Year parameter added
): Promise<CustomerListResponse> {
  const params: Record<string, string | number> = {
    page,
    per_page: perPage,
  };

  if (search) {
    params.search = search;
  }

  if (year !== undefined) {
    params.year = year;  // ← Year is passed
  }

  const response = await apiService.get<CustomerListResponse>('/customers', params);
  return castResponse<CustomerListResponse>(response);
}
```
