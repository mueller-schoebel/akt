# User Management Specification

This specification defines the backend API and frontend UI changes to allow administrators to manage user accounts.

## Goals

- Provide a secure administrative interface to manage application users.
- Support creating new users, editing roles and status, deleting users, and resetting passwords by an administrator.
- Ensure strict role-based access control (Admin role required).

## Core Behaviors

1. **Role-based Access**:
   - Only authenticated users with the `admin` role can access these administrative endpoints and views.
   - Non-admins receive `403 Forbidden` (`auth.admin_required`) on API level, whatever feature grants they hold. There is no delegable user-management right. AT-353 planned one and the owner dropped it on 2026-10-29 because of the escalation risks found in review (peer takeover, clone accounts, grant races) — see [permission-model.md](permission-model.md#readwrite-levels-and-user-management-at-353).
   - Admins may only assign roles from `USER_ROLES`. The requested role is whitespace-stripped first; anything else is rejected with `400 user.invalid_role`.

2. **User Operations**:
   - **List Users**: Fetch all users with pagination and search.
   - **Create User**: Create a user with specified username, email, password, and role.
   - **Update User**: Edit email, role (`user`/`admin`), or status (`is_active`).
   - **Reset Password**: Directly reset another user's password.
   - **Delete User**: Permanently remove a user account.

## User status "active" (`is_active`)

`is_active` is a boolean on `User`. It answers one question: may this account sign in and use the API? New users are active. It is unrelated to "recently signed in" (`last_login`) and to the soft deletion of an organization. `SuperAdmin` and `CustomerAccount` have no such flag.

### Effect of an inactive account

| Area | Behaviour |
| --- | --- |
| Login | Refused. With the correct password the answer is `auth.account_deactivated`; with a wrong one it is `auth.invalid_credentials`, like for an unknown account. `last_login` is not updated. |
| Existing sessions | Every authenticated request and every token refresh reads the user row, so the next one gets 401 `auth.user_not_found_or_inactive`. A rejected refresh also deletes the refresh cookie. |
| Reactivation | Sessions ended by the deactivation stay ended: the user's `token_version` was raised. After deactivation through the user management API, the user can sign in again with the same password. |
| Data | Nothing is deleted: the account, its role and its feature permissions stay. Username and e-mail stay taken within the organization. |
| Admin actions | An inactive user is still listed (filter `is_active`), and can still be edited, deleted, given permissions or a new password. None of this reactivates the account. |
| Last admin | Only active admins count. An admin cannot deactivate their own account (`user.self_lockout`), and the last active admin of an organization cannot be deactivated (`user.last_admin`). |

The organization's `user_count` statistic includes inactive users.

### Who changes it

- An organization admin, with the "Status active" switch in the user dialog (`PUT /api/auth/users/<id>`, JSON boolean). Deactivating or reactivating an **admin** needs the acting admin's current password; for other users it does not. Every actual change is written to the audit log with ids only (`audit.admin_privileged_action`, see [Authentication](authentication.md)).
- Operator tooling: provisioning of test and audit accounts (CLI) activates the accounts it manages and, depending on the command and its options, deactivates others. Accounts deactivated this way also lose their password, so they need a new one after reactivation.

Code: `principal_lookup.py` (per-request check), `auth_service.py` (login), `user_service.py` (change and revocation), `admin_lockout_guard.py` and `admin_reauth.py` (guards).

## API Contracts

All endpoints are prefixed with `/api/auth` and require a valid JWT token with administrative privileges.

### 1. `GET /users`

_Retrieves all users (paginated and searchable)._

- **Parameters**: `page` (int), `per_page` (int), `search` (string)
- **Response (200)**:

  ```json
  {
    "users": [
      {
        "id": 1,
        "username": "admin",
        "email": "admin@example.com",
        "role": "admin",
        "is_active": true,
        "created_at": "2026-07-16T12:00:00Z"
      }
    ],
    "pagination": {
      "page": 1,
      "per_page": 20,
      "total": 1,
      "pages": 1,
      "has_next": false,
      "has_prev": false
    }
  }
  ```

### 2. `POST /users`

_Admin creates a new user account._

- **Payload**:

  ```json
  {
    "username": "newuser",
    "email": "newuser@example.com",
    "password": "SecurePassword123!",
    "role": "user"
  }
  ```

- **Response (201)**: Created user object.

### 3. `PUT /users/<int:user_id>`

_Admin updates an existing user's details._

- **Payload**:

  ```json
  {
    "email": "updated@example.com",
    "role": "user",
    "is_active": false
  }
  ```

- **Response (200)**: Updated user object.

### 4. `DELETE /users/<int:user_id>`

_Admin permanently deletes a user account._

Only deleting an **admin** needs the acting admin's current password. Every deletion is written to the audit log with ids only (`audit.admin_privileged_action`, see [Authentication](authentication.md)).

- **Response (200)**: Success message.

### 5. `POST /users/<int:user_id>/reset-password`

_Admin resets a user's password. Every reset needs the admin's own current password._

- **Payload**:

  ```json
  {
    "password": "NewSecurePassword123!",
    "current_password": "AdminPass123!"
  }
  ```

- **Response (200)**: Success message.
- **Errors**: 400 `auth.reauth_required` (current password missing), 403 `auth.reauth_invalid` (wrong),
  409 `user.busy` (the user is being changed by another request; retry).

## UI Components

1. **Dashboard Tab**:
   - A new tab "Benutzer" (User Management) visible only to users with the `admin` role in `MainContent.tsx` / `tabItems.tsx`.
2. **User Table**:
   - Columns: Username, Email, Role, Status (Active/Inactive), Actions.
   - Search bar at the top to filter by username/email.
3. **Modals**:
   - **Create User Modal**: Username, email, password, and role selector.
   - **Edit User Modal**: Email, role selector, and active/inactive status toggle.
   - **Reset Password Modal**: New password input with validation rules and the admin's own current password.
   - **Delete Confirm**: Ant Design `Popconfirm` for delete operations.
