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

> **Shortened periods act at the next daily run.** Once the real run is on, a shorter period (an organization
> setting or the platform default) anonymizes everybody it newly covers. Before a shorter period is saved, the
> screens show how many people are due and ask for confirmation. There is no waiting time or dry run in between.

## Review the dry run

1. Run the command by hand. This is the main review step: it always answers, with the names of the
   organizations and the current numbers, and changes nothing.

   ```bash
   docker exec advent-backend flask apply-retention
   ```

2. Check that no organization is reported as `FAILED`, and that the numbers are plausible. If one is
   not, check the retention periods: the platform defaults (super admin) and the setting of the
   organization (`0` means never).
3. Check that the daily run works as well:

   ```bash
   docker logs --since 25h advent-backend 2>&1 | grep -iE 'retention (run|failed|applied)'
   ```

   Expect one `Retention run` line per organization with `"mode": "dry-run"`, and no
   `Retention run incomplete` or `retention failed for one org`. **No lines at all prove nothing:** the
   container may be new, its log may be rotated, or `LOG_LEVEL` may be higher than `INFO`.
4. Tell the admins of the affected organizations before the first real run.

| Field | Meaning |
| --- | --- |
| `customers`, `donators` | people who would be (or were) anonymized |
| `customers_blocked_open_prize` | expired customers kept because of an open prize |
| `portal_links_removed` | links between customer accounts and the organization |
| `portal_accounts_deleted` | customer accounts. **In a dry run a lower bound:** if a person is due in several organizations, each dry run still sees the account in use by the others, but the real run deletes it with the last one |
| `portal_accounts_unchecked` | accounts kept because another organization could not be checked |
| `logo_files_failed` | logo files that could not be deleted (always 0 in a dry run) |

If one of the last two is not 0, the line is a warning. The next run tries again; if the warning stays, look
at the `retention.audit` lines before it.

## Switch it on

1. Make sure that a current backup exists.
2. Find and remove old schedules of the command. A cron job or systemd timer with `--execute` anonymizes
   **regardless of `RETENTION_EXECUTE`**, so do this even if you leave the real run off:

   ```bash
   sudo grep -rn 'apply-retention' /etc/cron* /var/spool/cron /etc/systemd/system ~/.config/systemd/user 2>/dev/null
   systemctl list-timers --all
   ```

   Remove a cron line with `crontab -e` (of its user) or in its file. For a timer, run
   `sudo systemctl disable --now <name>.timer` and delete its `.timer` and `.service` files. Also check
   scripts that a schedule calls, and other hosts that have access to the container.
3. Set `RETENTION_EXECUTE=true` for this environment only. If the deployment follows
   `.github/deploy.yml.template`, set it as a GitHub Actions variable of the environment: each
   deployment writes `App/Backend/.env` again, so a manual change there is lost. Otherwise set it in
   `App/Backend/.env`.
4. Deploy, or recreate the backend container. A plain `docker restart` does not read the file again.
5. The first real run starts about a day after the last complete dry run. That can be a few minutes
   after the deployment, or up to a day later, so do not count on time to change your mind.
6. Afterwards, check the `Retention run` lines with `"mode": "execute"` and the events of the logger
   `retention.audit` for each organization: `retention applied` names the ids of the anonymized people,
   `retention run completed` follows when accounts and logo files are done as well.

To switch it off, remove the variable and deploy again. Data that is already anonymized stays so.

## Restore a backup

A restored database brings back people who were already anonymized, the retention periods of that time and an old
time of the last run. With `RETENTION_EXECUTE=true` the next run can therefore start minutes after the
backend, with periods that nobody has checked. From `App/` on the production host:

1. Set `RETENTION_EXECUTE=false` in `Backend/.env` and in the GitHub Actions variable, so that a deployment
   does not turn it on again. Then recreate the container. Stopping and starting it is not enough, because it
   keeps its old environment:

   ```bash
   ./scripts/ops/compose_prod.sh up -d --no-deps --force-recreate backend
   docker exec advent-backend printenv RETENTION_EXECUTE   # must print false
   ```

2. Stop the backend and restore the database
   ([steps](../devops/github-actions/deploy-gate/deploy-hardening.md#restore-the-pre-deploy-backup)).
3. Restore the uploads of the **same** backup set. The run deletes the logo files of anonymized donors, and the
   database dump does not contain them:

   ```bash
   age -d -i /path/to/age.key /path/to/backend_data_<timestamp>.tar.gz.age \
     | docker run --rm -i -v app_backend_data:/data alpine tar -C /data -xzf -
   ```

4. Start the backend. Check the retention periods and [review a dry run](#review-the-dry-run).
5. Only then [switch the real run on again](#switch-it-on). It anonymizes the people who came back with the
   backup.

## Failures

An organization that fails does not stop the others. The run then counts as incomplete and is
repeated about an hour later for all organizations; people who are already anonymized are not
counted again. If a step after the anonymization fails (customer accounts, logo files), `retention applied` is
logged without `retention run completed`, and the next run finishes the rest. People who are edited, or get
a new winning number or an open prize while the run works, are checked again and kept.

The last complete run is stored in `app_settings` under
`job_last_success_apply_retention` (Unix seconds), for dry runs as well.
