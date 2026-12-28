# Customer Management Year Integration User Flows

## 🔄 User Flow

### Scenario 1: Change Year

1. User opens app → Default year 2025 (from YearContext)
2. Customer list shows only customers with winning numbers for 2025
3. User selects year 2024 from dropdown
4. `YearContext.setYear(2024)` is called
5. Backend `PUT /api/year` is called
6. `CustomerList` useEffect triggers reload
7. `GET /api/customers?year=2024` is called
8. List shows only customers with winning numbers for 2024

### Scenario 2: Add Winning Number

1. User opens winning numbers form for customer
2. Year field is pre-filled with `currentYear` (e.g. 2025)
3. User enters only winning number (e.g. 42)
4. Submit → `POST /api/customers/{id}/winning-numbers` with `{number: 42, year: 2025}`
5. Backend validates UNIQUE constraint
6. Winning number is saved
7. Customer list updates automatically

### Scenario 3: URL Parameter

1. User opens `https://app.com/?aktuelles_jahr=2023`
2. `YearContext` reads URL parameter
3. `PUT /api/year` with year 2023
4. URL parameter is removed
5. Customer list shows data for 2023
