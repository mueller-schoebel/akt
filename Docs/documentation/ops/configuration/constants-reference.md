# Constants Reference

Centralized reference of all business rule constants used across AdventskalenderTombola.

**Modules:** `app/config/constants.py` (Backend) | `src/shared/constants/` (Frontend)

---

## Advent Calendar

| Constant          | Value | Purpose     |
| ----------------- | ----- | ----------- |
| `ADVENT_DAYS_MIN` | `1`   | Minimum day |
| `ADVENT_DAYS_MAX` | `24`  | Maximum day |

## Item/Prize

| Constant                        | Value  | Purpose            |
| ------------------------------- | ------ | ------------------ |
| `ITEM_NAME_MAX_LENGTH`          | `200`  | Max characters     |
| `ITEM_QUANTITY_MIN`             | `1`    | Min quantity       |
| `ITEM_UNIT_PRICE_MIN`           | `0.0`  | No negative prices |
| `ITEM_NOTES_MAX_LENGTH`         | `5000` | Max note length    |
| `ITEM_RAFFLE_START_DAY_DEFAULT` | `1`    | Start day          |
| `ITEM_RAFFLE_END_DAY_DEFAULT`   | `24`   | End day            |

## User & Authentication

| Constant              | Value                            | Purpose             |
| --------------------- | -------------------------------- | ------------------- |
| `USERNAME_MIN_LENGTH` | `3`                              | Min length          |
| `USERNAME_MAX_LENGTH` | `50`                             | Max length          |
| `EMAIL_MAX_LENGTH`    | `255`                            | Max length          |
| `PASSWORD_MIN_LENGTH` | `8`                              | Frontend validation |
| `PASSWORD_MAX_LENGTH` | `128`                            | Max length          |
| `USER_ROLES` (list)   | `["user", "admin"]` | Valid roles         |
| `DEFAULT_USER_ROLE`   | `"user"`                         | Default role        |

## Contact Information

| Constant                         | Value | Purpose     |
| -------------------------------- | ----- | ----------- |
| `DONATOR_NAME_MAX_LENGTH`        | `100` | Name field  |
| `DONATOR_STREET_MAX_LENGTH`      | `100` | Address     |
| `DONATOR_CITY_MAX_LENGTH`        | `100` | City        |
| `DONATOR_POSTAL_CODE_MAX_LENGTH` | `10`  | Postal code |
| `CUSTOMER_FIRST_NAME_MAX_LENGTH` | `100` | First name  |
| `CUSTOMER_LAST_NAME_MAX_LENGTH`  | `100` | Last name   |
| `CUSTOMER_EMAIL_MAX_LENGTH`      | `255` | Email       |
| `CUSTOMER_PHONE_MAX_LENGTH`      | `50`  | Phone       |

## Draw Assignments

| Constant                                  | Value                              | Purpose        |
| ----------------------------------------- | ---------------------------------- | -------------- |
| `DRAW_ASSIGNMENT_QUANTITY_MIN`            | `1`                                | Min quantity   |
| `DRAW_ASSIGNMENT_STATUS_DEFAULT`          | `"offen"`                          | Default status |
| `DRAW_ASSIGNMENT_STATUSES` (list)         | `["offen", "verteilt", "problem"]` | Valid statuses |
| `DRAW_ASSIGNMENT_DELIVERY_METHOD_DEFAULT` | `"Versand"`                        | Default method |

**Status meanings:** `"offen"` = pending, `"verteilt"` = delivered, `"problem"` = issue

## Delivery & JWT

| Constant                          | Value                     | Purpose            |
| --------------------------------- | ------------------------- | ------------------ |
| `DEFAULT_DELIVERY_METHODS` (list) | `["Versand", "Abholung"]` | Default options    |
| `TOKEN_TYPE_ACCESS`               | `"access"`                | Access token type  |
| `TOKEN_TYPE_REFRESH`              | `"refresh"`               | Refresh token type |

## Frontend Configuration

| Constant            | Value                      | Purpose          |
| ------------------- | -------------------------- | ---------------- |
| `APP_NAME`          | `"AdventskalenderTombola"` | Display name     |
| `API_TIMEOUT_MS`    | `10000`                    | Request timeout  |
| `DEFAULT_PAGE_SIZE` | `50`                       | Pagination size  |
| `YEAR_QUERY_PARAM`  | `"aktuelles_jahr"`         | Year query param |

## Frontend Storage Keys

| Constant               | Value              | Purpose       |
| ---------------------- | ------------------ | ------------- |
| `LS_KEY_ACCESS_TOKEN`  | `"access_token"`   | JWT token     |
| `LS_KEY_REFRESH_TOKEN` | `"refresh_token"`  | Refresh token |
| `LS_KEY_USER`          | `"user"`           | User object   |
| `LS_KEY_CURRENT_YEAR`  | `"aktuelles_jahr"` | Current year  |

## Validation Patterns (Frontend)

| Constant                 | Purpose          |
| ------------------------ | ---------------- |
| `EMAIL_REGEX`            | Email validation |
| `PHONE_REGEX`            | Phone validation |
| `PASSWORD_SPECIAL_CHARS` | `"!@#$%^&*()"`   |

---

## How to Add

See [Extract Variables Skill](../../../../.github/agents/skills/i18n/extract-variables.skill.md) for detailed workflow.  
Also: [Adding New Definitions Guide](../../../guides/reference/adding-new-definitions.md)

---

## Code References

- Backend: [`app/config/constants.py`](../../../../App/Backend/app/core/config/constants.py) | [`app/utils/api_endpoints.py`](../../../../App/Backend/app/core/shared/utils/api_endpoints.py)
- Frontend: [`src/shared/constants/`](../../../../App/Frontend/src/shared/constants)

---

**Legend:** `(list)` = array | German text in quotes = user-facing
