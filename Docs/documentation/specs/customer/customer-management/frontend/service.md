# Customer Frontend - Service

This document describes the service layer and API contracts for customer management.

## API URL convention

All endpoints must begin with `/api/` to match Flask-RESTX namespace registration.

## apiService wrapper behavior

- Central Axios wrapper
- JWT token in `Authorization: Bearer <token>`
- Token refresh on 401
- Request/response interceptors
- Returns `response.data` (not full Axios response)

## customerService methods

- getAllCustomers(page, perPage, search)
- getCustomerById(id)
- createCustomer(customerData)
- updateCustomer(id, customerData)
- deleteCustomer(id)
- addWinningNumber(customerId, data)
- removeWinningNumber(winningNumberId, customerId)
- getCustomersByYear(year)
- findCustomerByWinningNumber(number, year)

### Key tip

`apiService.get()` returns direct payload, so avoid `response.data.data` usage.
