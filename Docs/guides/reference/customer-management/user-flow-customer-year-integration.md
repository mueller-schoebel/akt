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

### Scenario 3: Shared link

1. User copies the address (address bar or the link button in the header), e.g. `https://app.com/?view=customers&aktuelles_jahr=2023&customers.page=2`
2. The recipient signs in if necessary; the address stays unchanged
3. The app opens that tab if the recipient has the permission, otherwise Home
4. `YearContext` takes the year from the address (it wins over the stored year) and keeps it there
5. Customer list shows page 2 of 2023

The address carries only view names, the year, page, sorting and filters. Search terms stay out of it, because they can be names (exception: block names, `shareSearch` on `<EntityList />`). Dialogs and expanded rows are not part of a link. A manual sign-out clears the address.
