# Customer Management Architecture and Models

## 📊 Database Schema

### Customer Table

| Column      | Type        | Nullable | Description                 |
| ----------- | ----------- | -------- | --------------------------- |
| id          | Integer     | No       | Primary key                 |
| first_name  | String(100) | No       | Customer's first name       |
| last_name   | String(100) | No       | Customer's last name        |
| street      | String(200) | Yes      | Street and house number     |
| city        | String(100) | Yes      | City name                   |
| postal_code | String(20)  | Yes      | Postal/ZIP code             |
| notes       | Text        | Yes      | Additional notes            |
| data_origin | String(20)  | Yes      | Who created the customer: `organizer` or `customer`; NULL = unknown |
| created_at  | DateTime    | No       | Creation timestamp (UTC)    |
| updated_at  | DateTime    | No       | Last update timestamp (UTC) |

**Data origin (#176):** `data_origin` is set once when the customer is created: `customer` if the Customer PWA created
it (ticket claim or contact form), otherwise `organizer`. Edits, accepted contact changes and added numbers leave it
as it is. The ticket and customer lists show it. Customers from before the column existed are `customer` if they had a
portal login at the time of the migration, otherwise unknown: deleting a login clears its link, so a missing link proves
nothing.

### WinningNumber Table

| Column      | Type     | Nullable | Description                |
| ----------- | -------- | -------- | -------------------------- |
| id          | Integer  | No       | Primary key                |
| customer_id | Integer  | Yes      | Foreign key to customer, NULL for a blank ticket |
| number      | Integer  | No       | The winning number         |
| year        | Integer  | No       | Year of the winning number |
| created_at  | DateTime | No       | Creation timestamp (UTC)   |
| late_claimed_at | DateTime | Yes  | Claimed in the PWA after the year's draw (UTC), else NULL |

**Late claims (#85):** claiming a blank ticket stays allowed after the year's draw. The claim then sets
`late_claimed_at` and logs `customer_claim.late` (organization, year, number; no personal data). The ticket and
customer lists show the marker. It is display only: no prize is withheld or reassigned because of it. A forced re-draw
leaves markers in place, and claims made before the column existed are not marked.

**Manual assignment (#234):** adding a number to a customer takes over the blank ticket with that number (row locked,
`claim_secret` unchanged) and only inserts a row if there is none. Removing a generated ticket (1..N of the year) from
its customer makes it blank again, so its printed QR code stays valid; any other number is deleted. Deleting a customer
still deletes their tickets.

**Constraints:**

- `UNIQUE(number, year)`: A winning number can only be assigned once per year
- `ON DELETE CASCADE`: Deleting a customer deletes all their winning numbers

## Models

- `Customer` (first_name, last_name, address, notes, timestamps)
- `WinningNumber` (customer_id, number, year, unique(number, year))

## Relationships

- `Customer` 1:N `WinningNumber`
- On delete customer -> cascade delete winning numbers

## Service layer (clean architecture)

- `CustomerService.create_customer()`
- `get_customer_by_id()`
- `get_all_customers()` with page/per_page/search
- `update_customer()`, `delete_customer()`
- `add_winning_number()`, `remove_winning_number()`
- `get_winning_numbers_by_year()`, `get_customer_by_winning_number()`

## Migration

- Alembic version: `43d69d803404_add_customer_and_winning_number_tables.py`
- Index: `ix_winning_number_customer_id`
- Unique constraint: `uix_winning_number_year`

## 🎯 Year Integration Data Relationships

### Important Business Rules

1. **A customer can have multiple winning numbers per year**
   - Example: Customer "Max Mustermann" has 2024: [42, 123, 456]

2. **In one year, a winning number can only belong to one customer**
   - Constraint: `UNIQUE (number, year)` on `WinningNumber` table
   - Example: Winning number 42 in year 2024 → only 1 customer

3. **ALL customers are displayed (regardless of year)**
   - Year filter affects only the `winning_numbers` list
   - Customers without winning numbers in the selected year have an empty list

## 📊 Database Queries

### Get customers by year

```sql
-- Without year filter (all customers)
SELECT * FROM customer;

-- With year filter (only customers with winning numbers in 2024)
SELECT DISTINCT c.*
FROM customer c
JOIN winning_number wn ON wn.customer_id = c.id
WHERE wn.year = 2024;
```

### Filter winning numbers of a customer

```sql
-- All winning numbers of a customer
SELECT * FROM winning_number WHERE customer_id = 1;

-- Only winning numbers for 2024
SELECT * FROM winning_number WHERE customer_id = 1 AND year = 2024;
```
