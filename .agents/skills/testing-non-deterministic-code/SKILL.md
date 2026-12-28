---
name: testing-non-deterministic-code
description: Explains how to test the cryptographically-random draw algorithm deterministically by mocking `secrets` with a seeded RNG, asserting on algorithm properties instead of exact outputs. Use when testing randomness-based or cryptographic backend code.
---

# Skill: Testing Non-Deterministic Code

**When to use:** Testing randomness-based algorithms, cryptographic operations, or code using `secrets` module.

**Status:** Documented from Ticket 101 (Draw Algorithm Security Refactoring)

## Problem

The draw algorithm uses cryptographic randomness (`secrets` module) for production security. However, tests need deterministic behavior to verify correctness without flaky/non-reproducible results.

**Key tradeoff:**

- Production: Use `secrets` for true randomness (non-seedable, cryptographically secure)
- Testing: Mock `secrets` to control randomness and verify algorithm properties

## Solution Pattern

### 1. Use `secrets` for production, mock for tests

**Production code** (`app/services/draw_algorithm.py`):

```python
import secrets

def execute_draw(self, items, ...):
    # Uses secrets.choice() and secrets.randbelow()
    day_index = secrets.choice(available_days)
    winning_number = secrets.choice(winnum_list)
```

**Test code** (`tests/test_draw_algorithm.py`):

```python
import random
from unittest import mock

# Create a seeded Random instance to control randomness
rng = random.Random(42)

def mock_choice(seq):
    """Using seeded random instead of true randomness."""
    return rng.choice(seq)

def mock_randbelow(n):
    """Use randrange instead of randbelow (available in all Python versions)."""
    return rng.randrange(n)

# Patch secrets with seeded randomness
with mock.patch('app.services.draw_algorithm.secrets.choice', side_effect=mock_choice), \
        mock.patch('app.services.draw_algorithm.secrets.randbelow', side_effect=mock_randbelow):
    result1 = algo1.execute_draw(items, blocks, ...)

# Reset and run again with same mocking
rng = random.Random(42)

with mock.patch('app.services.draw_algorithm.secrets.choice', side_effect=mock_choice), \
        mock.patch('app.services.draw_algorithm.secrets.randbelow', side_effect=mock_randbelow):
    result2 = algo2.execute_draw(items, blocks, ...)

# Verify deterministic behavior with mocking
assert result1['assignments'] == result2['assignments']
```

### 2. Import order matters

Put general imports at the top of test files, then specific test mocking:

```python
# ✅ CORRECT
import random
from collections import Counter
from unittest import mock

from app.services.draw_algorithm import DrawAlgorithm
```

NOT:

```python
# ❌ WRONG
from unittest import mock
import random  # Second import of same module

def test_something():
    ...
```

### 3. Test algorithm properties, not exact outputs

When using `secrets`, **don't seed the algorithm itself**. Instead, test that:

- ✅ All items are drawn
- ✅ Date range constraints are respected
- ✅ Block assignments stay together
- ✅ Double/triple winner limits are enforced

**Not:**

- ❌ "With seed=42, result must be X" (defeats the purpose of `secrets`)

### 4. Handle `randbelow()` compatibility

`random.Random.randbelow()` was added in Python 3.11. For compatibility:

```python
# Use randrange instead
return rng.randrange(n)  # Equivalent to randbelow(n)
```

## Anti-patterns to avoid

❌ **Seed the production algorithm for determinism** (violates security requirement)

```python
# DON'T DO THIS
algo = DrawAlgorithm(seed=12345)  # Breaks cryptographic randomness
```

❌ **Hardcode expected values in tests** (makes tests brittle)

```python
# DON'T DO THIS
assert result['day'] == 7  # Fails when randomness changes
```

❌ **Mix import order** (causes linting failures)

```python
# DON'T DO THIS
from unittest import mock
import random  # Ruff complains about unsorted imports
```

## Security Implications

| Use case                  | Module                   | Why                                                      |
| ------------------------- | ------------------------ | -------------------------------------------------------- |
| **Production randomness** | `secrets`                | Cryptographically secure, suitable for raffle draws      |
| **Testing with control**  | Mock + `random.Random()` | Deterministic for assertions, doesn't leak to production |
| **General purpose**       | `random`                 | Not cryptographically secure, don't use for security     |

## Related Documentation

- [Backend Quality Checks](../../../Docs/documentation/ops/security/security-practices/code-quality/backend-quality.md)
- [Security Practices](../../../Docs/documentation/ops/security/security-practices/)
- Python docs: [secrets module](https://docs.python.org/3/library/secrets.html)
