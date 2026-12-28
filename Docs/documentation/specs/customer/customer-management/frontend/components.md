# Customer Frontend - Components

This document describes the main UI components for customer management.

## CustomerList

- Table with pagination, search, actions
- Needs pieces: loading state, page state, search term, form modals
- Row actions: edit/delete/add winning numbers

## CustomerForm

- Handles create/update
- Validation rules for name and address fields
- `onFinish` persists data via customerService

## WinningNumberForm

- Adds winning numbers for customer
- Validates number and year
- Calls customerService.addWinningNumber
