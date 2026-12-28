# i18n Key Naming Conventions

Use **domain.action** or **domain.subdomain.item** pattern. Group related keys hierarchically.

---

## Hierarchy Pattern

```json
{
  "button.save",
  "button.delete",
  "common.loading",
  "error.notFound",
  "auth.password",
  "customer.list.title",
  "prize.form.donate"
}
```

---

## Core Domains

| Domain          | Purpose        | Examples                             |
| --------------- | -------------- | ------------------------------------ |
| **common**      | Global strings | save, cancel, delete, loading, error |
| **button**      | Button labels  | save, delete, create, export         |
| **navigation**  | Menu items     | home, customers, prizes, draw        |
| **auth**        | Login/auth     | login, email, password, loginFailed  |
| **validation**  | Form errors    | required, email, minLength           |
| **error**       | Error messages | notFound, unauthorized, serverError  |
| **label**       | Form labels    | name, email, phone, address          |
| **placeholder** | Input hints    | enterName, enterEmail, selectOption  |

**Feature domains:** `customer`, `prize`, `draw`, etc. (hierarchical: `customer.list.title`, `customer.form.name`)

---

## Naming Rules

| ✅ DO                                  | ❌ DON'T                                                               |
| -------------------------------------- | ---------------------------------------------------------------------- |
| camelCase: `emailAddress`              | Underscores: `email_address`                                           |
| Descriptive: `customer.form.nameLabel` | Single letter: `c`, `l`                                                |
| Group related: `customer.list.*`       | Repeat domain: `customer.customerName`                                 |
| Specific: `button.saveCustomer`        | Deeply nested: `customer.management.screen.list.table.header.row.cell` |

---

## Common Patterns

**Actions:** `entity.create`, `entity.edit`, `entity.delete`, `entity.view`

**Status:** `status.active`, `status.pending`, `status.completed`

**Lists:** `entity.list.title`, `entity.list.empty`, `entity.list.loading`

**Forms:** `entity.form.title`, `entity.form.save`, `entity.form.field`

---

## Usage

```tsx
const { t } = useTranslation('shared')

// ✓ Good
<Input placeholder={t('placeholder.enterEmail')} />
<Button>{t('button.save')}</Button>

// ✗ Bad
<Input placeholder="Enter email" />
```

---

## Validation

**Translation parity:** Both `de.json` and `en.json` must have identical keys.

**Check keys match:**

```bash
diff <(jq -r 'paths(scalars) | join(".")' de.json | sort) \
     <(jq -r 'paths(scalars) | join(".")' en.json | sort)
```

---

## Links

- [Frontend Setup](./i18n-setup.md)
- [Quick-Start](../i18n-quick-start.md)
- [Testing](../../testing/i18n-integration-testing.md)
