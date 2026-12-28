# Usability review template

Copy to `Docs/documentation/ops/analytics/reviews/YYYY-MM-DD.md` and fill in. Process and threshold rules:
[Usability review routine](usability-review-routine.md). Aggregated numbers only, no personal data.

```markdown
# Usability review YYYY-MM-DD

- Window: YYYY-MM-DD to YYYY-MM-DD
- Owner: <role>
- Data pass: agent draft | manual
- Inputs available: Umami yes/no, api_error yes/no, feedback yes/no
- Previous report: <link>

## Funnels

| Flow            | Started | Completed | Rate | Last review | Rule hit |
| --------------- | ------- | --------- | ---- | ----------- | -------- |
| form_* (<form>) |         |           |      |             |          |
| draw            |         |           |      |             |          |
| export (<type>) |         |           |      |             |          |

## Top api_error codes

| Rank | error_code | status_class | Count | Last review | New? | Rule hit |
| ---- | ---------- | ------------ | ----- | ----------- | ---- | -------- |

## Lists and screens

- Unused screens:
- Frequent empty search results:

## Feedback

- <source>: <observation, no names>

## Answers to the routine questions

1. Largest funnel drop:
2. New or growing error codes:
3. Draw failures and re-runs:
4. Unused screens and empty searches:
5. Feedback vs. numbers:
6. Effect of earlier usability tickets:

## Findings

| #   | Finding | Rule | Evidence | Ticket | Decision |
| --- | ------- | ---- | -------- | ------ | -------- |

## Watch (below threshold)

-

## Event gaps

-
```
