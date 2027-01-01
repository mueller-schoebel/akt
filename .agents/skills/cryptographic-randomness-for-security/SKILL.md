---
name: cryptographic-randomness-for-security
description: Explains when to use `secrets` vs `random` for security-sensitive operations like raffle draws, and how to mock `secrets` with a seeded RNG for deterministic tests. Use when implementing or testing randomness-based backend logic.
---

# Skill: Cryptographic Randomness for Security

**When to use:** Generating random values for security-sensitive operations (raffle draws, random selections, token generation).

**Status:** Documented from Ticket 101 (Security Refactoring: Random → Secrets Module)

## Problem

Using `random.Random` for security operations is vulnerable:

- 🔓 **Predictable output** (CSPRNG stream can be predicted)
- 🎲 **Not for security** (`random` is for simulations/games, not cryptography)
- ⚠️ **Seeded determinism** (Seeds can be guessed or leaked)

Using `secrets` for testing is inflexible:

- 🔄 **Non-seeded** (`secrets` doesn't support `seed()` for reproducibility)
- 🧪 **Test flakiness** (Tests fail randomly, hard to debug)

## Solution Pattern

### 1. Production: Use `secrets` module

For any security operation:

```python
import secrets

# ✅ GOOD: Secure random selection
selected_day = secrets.choice(available_days)
random_number = secrets.randbelow(100)

# ❌ BAD: Not cryptographically secure
import random
selected_day = random.choice(available_days)  # Predictable!
```

### 2. Testing: Mock `secrets` with seeded `random`

For deterministic tests:

```python
import random
from unittest import mock

# Create seeded generator for reproducibility
rng = random.Random(42)  # Fixed seed for deterministic tests

def mock_choice(seq):
    """Mock secrets.choice with seeded random"""
    return rng.choice(seq)

def mock_randbelow(n):
    """Mock secrets.randbelow with seeded random"""
    # Use randrange instead of randbelow for compatibility
    return rng.randrange(n)

# Use in tests
with mock.patch('app.services.draw_algorithm.secrets.choice',
                side_effect=mock_choice), \
     mock.patch('app.services.draw_algorithm.secrets.randbelow',
                side_effect=mock_randbelow):
    # Test code - now deterministic
    result = draw_raffle(tickets=100, quantity=10)
    assert len(result['winners']) == 10
```

### 3. Real-world example (Raffle Draw)

**Production code:**

```python
import secrets

class DrawAlgorithm:
    def select_winner(self, available_tickets: list) -> int:
        """Use cryptographically secure randomness"""
        return secrets.choice(available_tickets)

    def select_quantity(self, max_quantity: int) -> int:
        """Secure random number selection"""
        return secrets.randbelow(max_quantity)
```

**Test code:**

```python
import random
from unittest import mock

class TestDrawAlgorithm:
    def test_draw_deterministic(self):
        """Test with deterministic seeded randomness"""
        rng = random.Random(42)

        with mock.patch('app.services.draw_algorithm.secrets.choice',
                       side_effect=lambda seq: rng.choice(seq)), \
             mock.patch('app.services.draw_algorithm.secrets.randbelow',
                       side_effect=lambda n: rng.randrange(n)):

            algorithm = DrawAlgorithm()
            result1 = algorithm.select_winner([1, 2, 3])
            result2 = algorithm.select_winner([1, 2, 3])

            # Second run with new rng produces same results
            rng = random.Random(42)
            with mock.patch(...):
                result3 = algorithm.select_winner([1, 2, 3])
                assert result1 == result3  # Deterministic!
```

## API Reference

### `secrets` module (Production)

```python
import secrets

# Select random element (no index!)
secrets.choice([1, 2, 3])  # Returns 1, 2, or 3
secrets.choice("abc")      # Returns 'a', 'b', or 'c'

# Random integer in range [0, n)
secrets.randbelow(100)     # Returns 0-99

# Random integer in range [a, b]
secrets.randbelow(100) + 1  # Or use: random.Random().randint(1, 100)

# Cryptographic tokens
secrets.token_hex(16)      # 32-char hex string
secrets.token_urlsafe(16)  # URL-safe token
```

### `random.Random` for testing

```python
import random

rng = random.Random(42)  # Seeded generator

# Same API as secrets
rng.choice([1, 2, 3])    # Deterministic
rng.randrange(100)       # Use randrange, not randbelow
rng.randint(1, 100)      # Alternative for closed range [a, b]
```

## Important: `randbelow()` vs `randrange()`

`secrets.randbelow(n)` is secure but not available in `random.Random` for all Python versions.

**For compatibility, use:**

```python
# Production
import secrets
secrets.randbelow(100)  # ✅ Secure

# Testing
import random
rng = random.Random(42)
rng.randrange(100)      # ✅ Compatible substitute
```

## Anti-patterns to avoid

### ❌ Using seeded `random` in production

```python
# WRONG: This is predictable!
import random
random.seed(42)  # Publicly known seed
selected = random.choice(tickets)  # Attacker can predict
```

### ❌ Using `secrets` without mocking in tests

```python
# WRONG: Non-deterministic tests
def test_draw():
    result = draw_algorithm.select_winner()  # Random output!
    assert result == 42  # Flaky test 🔴
```

### ❌ Mixing seeded and non-seeded randomness

```python
# WRONG: Inconsistent behavior
import secrets
import random

rng = random.Random(42)
secrets.choice(tickets)  # Uses system entropy
rng.choice(tickets)      # Uses seed 42
# Tests fail because they're not deterministic!
```

## Testing Strategy

**Test PROPERTIES, not exact values:**

```python
# ❌ BAD: Tests exact deterministic output
def test_draw():
    result = draw_algorithm.execute()
    assert result == {
        'winner': 42,
        'quantity': 7,
        ...
    }

# ✅ GOOD: Tests algorithm properties
def test_draw():
    result = draw_algorithm.execute(total_tickets=1000)

    # Test invariants, not outputs
    assert len(result['assignments']) > 0
    assert all(1 <= ticket <= 1000 for ticket in result['assignments'])
    assert len(result['winners']) == len(set(result['winners']))  # No duplicates
```

## Security Considerations

| Aspect             | `random`                      | `secrets`                    |
| ------------------ | ----------------------------- | ---------------------------- |
| **Entropy Source** | Pseudo-random (seedable)      | System CSPRNG                |
| **Predictability** | ⚠️ High (seed can be guessed) | ✅ Cryptographically secure  |
| **Seeding**        | ✅ Supported                  | ❌ Not supported             |
| **Use Case**       | Simulations, testing          | Security-critical operations |

**Golden Rule:**

- 🔐 Production + Security = `secrets`
- 🧪 Testing + Determinism = Mock `secrets` with seeded `random`
- ❌ NEVER swap them

## Related Documentation

- [Python `secrets` module](https://docs.python.org/3/library/secrets.html)
- [Backend Quality Checks](../../../Docs/documentation/ops/security/security-practices/code-quality/backend-quality.md)
- [Bandit Security Checks](https://bandit.readthedocs.io/)
- [OWASP: Insufficient Random Values](https://owasp.org/www-community/attacks/Insufficient_Randomness)
