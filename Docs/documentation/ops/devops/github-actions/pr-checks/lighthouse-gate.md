# Lighthouse gate

Workflow: `.github/workflows/lighthouse.yml`. It runs on the `dev` to `main` release PR and on manual dispatch.
Config: `App/Frontend/.lighthouserc.json`, pinned by `lighthouseConfig.test.ts`.

## Decision (#28)

| Category       | Minimum (median of 5 runs) | Gate |
|----------------|---------------------------:|------|
| Performance    |                       0.85 | hard |
| Accessibility  |                       0.85 | hard |
| Best practices |                       0.90 | hard |

- Performance stays a hard gate. The threshold is not lowered; it was raised from 0.60 to 0.85 after the login page
  work (#64).
- Five runs and the median stay as they are.
- There is no bundle-size gate in this workflow. Performance covers the effect of JavaScript size on the login screen.

## Past runs

Runs in which the Lighthouse step was a hard gate and either passed or failed. Runs that stopped earlier (install,
build, no runner) are left out. A re-run counts once, with its last attempt. Dates are 2026.

| Measurement method                              | Period         | Passed | Failed in the Lighthouse step |
|-------------------------------------------------|----------------|-------:|------------------------------:|
| 3 runs, best run counts                         | 09-21 to 11-22 |     17 |                            15 |
| 5 runs, median, API on a second origin          | 12-11          |      2 |                             2 |
| 5 runs, median, API on the same origin (current) | 12-28          |      1 |                             0 |

- Of the 15 failures in the first row, scores were still logged for 5, all below 0.6. For the other 10 the logs have
  expired.
- Re-runs hide further failures: four earlier attempts of three runs in the first row also failed in the Lighthouse
  step. One of these runs passed on a later attempt at the same commit.
- The cause of the older failures was not determined per run. Only the last row and the dispatches below describe
  the current gate.

## Measured spread (current method)

10 manual dispatches on one commit on `ubuntu-latest` (2026-12-28 and 29), 50 audits:

| Run | Performance median | Min | Max | Accessibility | Best practices | Result  |
|----:|-------------------:|----:|----:|--------------:|---------------:|---------|
| 1 | 0.70 | 0.68 | 0.80 | 0.98 | 0.96 | success |
| 2 | 0.70 | 0.67 | 0.82 | 0.98 | 0.96 | success |
| 3 | 0.77 | 0.76 | 0.84 | 0.98 | 0.96 | success |
| 4 | 0.72 | 0.72 | 0.78 | 0.98 | 0.96 | success |
| 5 | 0.71 | 0.69 | 0.80 | 0.98 | 0.96 | success |
| 6 | 0.70 | 0.68 | 0.81 | 0.98 | 0.96 | success |
| 7 | 0.74 | 0.70 | 0.81 | 0.98 | 0.96 | success |
| 8 | 0.75 | 0.73 | 0.77 | 0.98 | 0.96 | success |
| 9 | 0.77 | 0.76 | 0.78 | 0.98 | 0.96 | success |
| 10 | 0.75 | 0.74 | 0.77 | 0.98 | 0.96 | success |

- Failed runs: 0 of 10. With 10 runs this only shows that the flaky rate is very likely below 30 %.
- Performance medians ranged from 0.70 to 0.77, single audits from 0.67 to 0.84. No single audit was below 0.6.
- Accessibility and best practices did not vary.

At the time the margin to the threshold of 0.60 was at least 0.10. The later ratchet is described below.

## After the login performance work (#64)

`dev` and the change for #64, dispatched the same night (2027-01-02), 5 audits per run:

| Code   | Runs | Run medians | Single audits | Total blocking time (run medians) |
|--------|-----:|------------:|--------------:|----------------------------------:|
| before |    3 |   0.71–0.77 |     0.69–0.87 |                        473–691 ms |
| after  |    4 |   0.85–0.88 |     0.81–0.95 |                        143–241 ms |

- The login page downloaded the `latin-ext` font files on every visit; the font faces now carry a `unicode-range`.
- The first render and the login screen run as transitions, which splits one long main-thread task.

Second round, the main chunk (`dev` and the change dispatched the same night, 2027-01-02, 5 audits per run):

| Code   | Runs | Run medians | Single audits | Largest contentful paint (run medians) |
|--------|-----:|------------:|--------------:|---------------------------------------:|
| before |    3 |   0.86–0.88 |     0.83–0.97 |                             2.2–3.1 s |
| after  |    5 |   0.90–0.92 |     0.76–0.92 |                             2.8–2.9 s |

- The main chunk went from about 340 kB to 280 kB compressed. The texts of the signed-in screens load with the
  signed-in shell, the theme menu on its first use and the error page after an error.
- The login page texts are the sections listed in `App/Frontend/vite-plugins/localeParts.ts`.
- 0.85 is 0.05 below the lowest run median (0.90). Run medians of identical code have differed by up to 0.07
  (first table above), so an unlucky dispatch could land close to the limit. Two of the 25 audits were below 0.85
  (0.76 and 0.84); the median absorbs single outliers.

## Where the reports go

The reports are written to the runner and uploaded as the workflow artifact `lighthouse-report` (30 days). The job
summary lists median, minimum, maximum and all five scores, also when the gate fails.

Until #28 the median report went to `temporary-public-storage`, a public Google Storage bucket, and its link was
printed in the public job log. The artifact is not private either: in a public repository, signed-in GitHub users can
download it. The audited page is the login screen without a backend.

## Reading a failure

1. Open the job summary. A median close to 0.85 with a wide range points to runner noise; all runs below 0.85 point to a
   regression.
2. Download the artifact and compare LCP and total blocking time with a passing run.
3. Do not lower the threshold. Performance work is tracked in #64.
