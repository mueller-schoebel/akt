# Draw Algorithm & Workflow

Deep dive into the constraint satisfaction algorithm and tombola execution workflow.

## Data Model

**Core Entities:**

```text
Prize
├── Name, description, value
├── Donor (FK)
├── Constraints (date range, block ID)

Winning Number
├── Number (unique)
├── Buyer (FK, optional)
└── Status (sold/unsold)

Buyer
├── Name, contact details
└── Winning numbers (1:N)

Donor
├── Name, contact details
└── Donated prizes (1:N)

Draw
├── Execution date
├── Parameters (limits, constraints)
└── Results (prize → day + winning number)
```

## Draw Algorithm

**Input:**

- List of all prizes with constraints
- List of all winning numbers (sold/unsold)
- Draw parameters (multiple winner limits, etc.)

**Constraints:**

1. **Day Distribution:** Each day (1-24) gets min. 1, max. N prizes
2. **Evenness:** Distribute prizes as evenly as possible
3. **Date Range:** Prize X only between day A and day B
4. **Block Draws:** Prizes with same block ID on same day
5. **Multiple Winner Limits:**
   - Same winning number max. 2x (configurable)
   - Same winning number max. 3x for exceptions
6. **Value Distribution:** Strategically place high-value prizes

**Output:**

- Assignment: Prize → (day, winning number)
- Statistics: Distribution, multiple winners, unsold winning numbers

**Algorithm Approach:**

- Constraint Satisfaction Problem (CSP)
- Backtracking with heuristics
- Optional: Simulated Annealing for optimization

## Workflow: Execute Tombola

**Phase 1: Preparation**

```text
┌─────────────────┐
│ Record prizes   │ → Assign donors
└─────────────────┘   → Set constraints
        ↓
┌─────────────────┐
│ Record buyers   │ → Assign winning numbers
└─────────────────┘   → Contact details (optional)
```

**Phase 2: Draw**

```text
┌──────────────────┐
│ Start draw       │ → Set parameters
└──────────────────┘   → Check constraints
        ↓
┌──────────────────┐
│ Algorithm runs   │ → Calculate distribution
└──────────────────┘   → Show preview
        ↓
┌──────────────────┐
│ Manual adjustment│ → Optimize if needed
└──────────────────┘   → Finalize
```

**Phase 3: Documentation**

```text
┌──────────────────┐
│ Generate export  │ → PDF lists
└──────────────────┘   → Excel tables
        ↓              → Tax authority report
┌──────────────────┐
│ Notify winners
└──────────────────┘
```

## Example: Constraint Scenario

**Scenario:**

- 30 prizes for 24 days (some days multiple prizes)
- Prize "Wellness Weekend" (€500) only between Dec 15-20
- Prizes "Bottle of Wine A, B, C" as block on same day
- Max. 2 wins per winning number
- 200 sold winning numbers out of 500 available

**Solution:**

```text
Day 1:  Winning number 42  → Prize "Book"
Day 2:  Winning number 123 → Prize "Voucher"
...
Day 17: Winning number 89  → Prize "Wellness Weekend"
Day 18: Winning number 42  → Prize "Bottle of Wine A"  (2nd win!)
        Winning number 156 → Prize "Bottle of Wine B"  (block)
        Winning number 234 → Prize "Bottle of Wine C"  (block)
...
```

## Related Documentation

- [Business Requirements](business-requirements.md) — Overview and features
- [Technical Specs](../../../) — Implementation details
