# Common Pitfalls - PowerShell

## Problem 1: Execution Policy

`flask db migrate` may fail due policy or script restrictions.

### Fix

```powershell
python -m flask db migrate -m 'Add new table'
```

## Problem 2: Quotes

PowerShell treats double quotes in arguments differently.

### Fix

```powershell
python -m flask db migrate -m 'Add item table with blocks'
```
