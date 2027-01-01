# Daily retention run

The backend checks about once a day which customers and donors are past the retention period of
their organization (job `apply_retention`, see `daily_jobs()` in
`App/Backend/app/core/config/app_factory_jobs.py`). It does the same as `flask apply-retention`.
No cron job is needed.

**By default this is a dry run: it logs counts and changes nothing.** Anonymizing cannot be undone,
so it starts only after an operator sets `RETENTION_EXECUTE=true`.

| `RETENTION_EXECUTE` | Effect |
| --- | --- |
| unset, `false` or any value other than `true` | dry run |
| `true` | anonymizes, with the same `retention.audit` log events as `flask apply-retention --execute` |

Organizations marked as deleted and demo organizations are skipped. Customers with an open prize are kept and
counted. The command line does not read the variable: there, only `--execute` counts.

## Review the dry run

1. Find the log lines with the message `Retention run` and `"mode": "dry-run"`. There is one per
   organization, with counts only (`LOG_LEVEL` must be `INFO` or `DEBUG`):

   ```bash
   docker logs --since 25h advent-backend 2>&1 | grep '"Retention run'
   ```

   | Field | Meaning |
   | --- | --- |
   | `customers`, `donators` | people who would be anonymized |
   | `customers_blocked_open_prize` | expired customers kept because of an open prize |
   | `portal_links_removed`, `portal_accounts_deleted` | links to customer accounts, and accounts, that would be removed |

   To see the numbers at once, with the names of the organizations:

   ```bash
   docker exec advent-backend flask apply-retention
   ```

2. Check that no `Retention run incomplete` line follows. If there is one, the
   `retention failed for one org` line before it names the organization and the error.
3. Check that the numbers are plausible. If one is not, check the retention periods: the platform
   defaults (super admin) and the setting of the organization (`0` means never).
4. Tell the admins of the affected organizations before the first real run.

## Switch it on

1. Make sure that a current backup exists.
2. Set `RETENTION_EXECUTE=true` for this environment only. If the deployment follows
   `.github/deploy.yml.template`, set it as a GitHub Actions variable of the environment: each
   deployment writes `App/Backend/.env` again, so a manual change there is lost. Otherwise set it in
   `App/Backend/.env`.
3. Deploy, or recreate the backend container. A plain `docker restart` does not read the file again.
4. The first real run starts about a day after the last complete dry run. That can be a few minutes
   after the deployment, or up to a day later, so do not count on time to change your mind.
5. Afterwards, check the `Retention run` lines with `"mode": "execute"` and the `retention applied`
   events (logger `retention.audit`).

To switch it off, remove the variable and deploy again. Data that is already anonymized stays so.

## Failures

An organization that fails does not stop the others. The run then counts as incomplete and is
repeated about an hour later for all organizations; people who are already anonymized are not
counted again. The last complete run is stored in `app_settings` under
`job_last_success_apply_retention` (Unix seconds), for dry runs as well.
