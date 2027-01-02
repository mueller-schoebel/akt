# Backup Check and Failure Alerts

Two hosts take part in the backup: the production host writes the sets (`backup_db.sh`), the home server
pulls and archives them (`ops/pull_backups.sh`) and restores one every week (`ops/restore_test.sh`).

| Job | Host | Alert when a run fails | Alert when no run happens |
|---|---|---|---|
| `tombola-db-backup` | production | `tombola-db-backup-alert@` | `tombola-backup-check` |
| `tombola-backup-check` | production | `tombola-db-backup-alert@` | monitor behind `HC_PING_URL` (optional) |
| `tombola-backup-pull` | home server | `tombola-backup-archive-alert@` | monitor behind `HC_PING_URL` |
| `tombola-restore-test` | home server | `tombola-backup-archive-alert@` | monitor behind `HC_PING_URL` |

`OnFailure=` only reacts to a run that failed. A timer that is disabled or a host that is off is only
noticed by a monitor that expects a ping (Healthchecks or similar).

## What the check does

`App/scripts/ops/check_backups.sh` runs daily at 06:00 UTC. It only reads file names and the first bytes of
each file, needs no private key and changes nothing. It fails if

- the newest encrypted set is more than 26 hours old (by the UTC time in the file name),
- that set lacks the database dump, the roles or the uploads,
- an `.age` file does not start with the age header,
- an unencrypted backup file lies in the directory or below it, including dumps and archives under other names,
- the directory is missing or cannot be read.

Each unencrypted file prints one line starting with `PLAINTEXT BACKUP`. The check does not delete it. Whether
an encrypted file can be decrypted is shown by the restore test, not by this check.

Deploy backups count as well if they go to the same directory. The check does not wait for a running backup,
so a hanging backup is reported too. After a long downtime it may therefore alert once before the
catch-up backup has finished.

Settings in `/etc/tombola/db-backup.env`, which the backup uses too:

| Variable | Default | Meaning |
|---|---|---|
| `DB_BACKUP_DIR` | `/var/backups/adventskalender-tombola` | directory to check |
| `BACKUP_MAX_AGE_HOURS` | `26` | limit for the newest set |
| `NTFY_URL` | empty | ntfy topic for alerts; without it the alert only goes to the journal. Only an HTTP 2xx answer counts as sent, not a redirect |
| `HC_PING_URL` | empty | pinged on success, with `/fail` on failure |

If you move the backup or the check to another time, keep them more than 2 hours but less than 26 hours
apart. Otherwise a missed night is only reported a day later, or a good one raises an alert.

## Install on the production host

The checkout must already contain the script. If it is not at the path in `ExecStart=`, adjust the unit.

```bash
cd /home/runner/AdventskalenderTombola/App/scripts/systemd
sudo install -m 644 tombola-backup-check.service tombola-backup-check.timer /etc/systemd/system/
# The alert unit belongs to the backup; install it if this prints nothing:
systemctl cat 'tombola-db-backup-alert@.service'
sudo install -m 644 tombola-db-backup-alert@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tombola-backup-check.timer
```

Verify:

```bash
sudo systemctl start tombola-backup-check.service; journalctl -u tombola-backup-check.service -n 20 --no-pager
sudo systemctl start 'tombola-db-backup-alert@test.service'   # must arrive as an ntfy message
systemctl list-timers 'tombola-*'
```

## Install on the home server

The drop-ins add the alert and leave a unit with adjusted paths as it is.

```bash
cd /opt/AdventskalenderTombola/App/scripts/systemd
sudo install -m 644 tombola-backup-archive-alert@.service /etc/systemd/system/
sudo install -d -m 755 /etc/tombola
sudo touch /etc/tombola/backup-alert.env && sudo chmod 600 /etc/tombola/backup-alert.env
sudoedit /etc/tombola/backup-alert.env   # NTFY_URL=https://<ntfy host>/<topic>
for unit in tombola-backup-pull tombola-restore-test; do
  sudo install -d "/etc/systemd/system/$unit.service.d"
  printf '[Unit]\nOnFailure=tombola-backup-archive-alert@%%n.service\n' |
    sudo tee "/etc/systemd/system/$unit.service.d/alert.conf" >/dev/null
done
sudo systemctl daemon-reload
```

Verify:

```bash
systemctl show -p OnFailure tombola-backup-pull.service tombola-restore-test.service
sudo systemctl start 'tombola-backup-archive-alert@test.service'   # must arrive as an ntfy message
sudo grep -c '^HC_PING_URL=.' /etc/tombola/backup.env /etc/tombola/restore-test.env   # 1 each
```

Use one check per job in the monitor: daily for the pull, weekly for the restore test, each with a grace
period of 2 hours.

## Remove

```bash
sudo systemctl disable --now tombola-backup-check.timer
sudo rm /etc/systemd/system/tombola-backup-check.{service,timer}
sudo systemctl daemon-reload
```

Tests: `bash App/scripts/backup_encryption_test.sh` (needs `age`).
