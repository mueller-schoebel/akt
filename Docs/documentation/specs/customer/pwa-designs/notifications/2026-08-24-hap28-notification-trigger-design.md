# HAP-28: Notification trigger on door-open / win — design

Finishes the push-notification chain started in HAP-27: sends the actual
Web Push payload once `CalendarClock`'s resolved "today" reaches a day
with a winner.

## Trigger: short-interval poll reading CalendarClock, never a separate clock

AC1 requires the trigger to fire off `CalendarClock`'s resolved date, not
a standalone wall-clock check — important because a demo org's date is
whatever an admin last set via the date slider (HAP-26), which can jump
forward or backward at any moment outside the real calendar. There's no
event to subscribe to for "the date changed" (`CalendarClock` is a plain
DB row, not a pub/sub source), so the trigger is a background job
(`app/core/shared/jobs/notification_trigger.py`, registered in
`register_background_jobs`) polling every 1 minute — short enough to feel
prompt during a live demo (AC3), while `NotificationLog` (new org-bind
table, one row per already-processed calendar day) makes every poll a
no-op once a day's winners have already been notified, regardless of how
often the job actually runs.

## One notification per account, not per assignment

A customer who won two prizes on the same day gets one push, not two —
`send_win_notification` (`app/features/tombola/draw/domain/push_sender.py`)
takes a `customer_account_id` and sends to every subscribed device of
that account, generically pointing at `MyPrizesScreen` rather than
naming a specific prize. `NotificationTriggerService.check_and_notify_org`
collects the *distinct* set of winning accounts for the day before calling
it.

## Idempotency scope: per (org, day), claimed before sending

`NotificationLog` is written (and committed) *before* the send loop, not
after — the unique constraint on `notified_date` is the actual at-most-once
guard: with gunicorn running multiple workers, each running its own
1-minute-interval scheduler, both workers can pass the row's initial
existence check for the same (org, day) at nearly the same moment; the
insert-and-commit is what actually decides which worker sends and which
one backs off (catching the resulting `IntegrityError` and returning
early). An earlier version of this design wrote the log row only *after*
the send loop, which left the whole loop's duration — plus every push
service's network round-trip — as the race window; claiming first shrinks
that window to a single INSERT and also releases the read transaction
before any outbound HTTP happens (avoiding a long-lived "idle in
transaction" connection on the org bind, the same hazard the test suite's
own conftest.py documents for a different reason).

A crash *after* the claim commits but before every account has been sent
to means those remaining accounts are simply not notified for that day —
accepted trade-off for a raffle app, not a billing system: an occasional
missed or duplicate "you won" push is a minor annoyance, not a correctness
bug.

## VAPID keys: now actually used

HAP-27 generated `VAPID_PUBLIC_KEY`/`VAPID_PRIVATE_KEY` but nothing
consumed the private key. This ticket wires it into `pywebpush.webpush()`
— the raw base64url private key `generate_vapid_keypair()` produces is
exactly the string format `pywebpush`/`py_vapid`'s `Vapid02.from_string()`
accepts, so no re-encoding was needed.

## Stale subscription cleanup

A push service returns 404/410 when a subscription's endpoint no longer
exists (browser uninstalled, permission revoked, etc.). `push_sender.py`
deletes the `PushSubscription` row on those two status codes; any other
failure (5xx, network error) is logged and the subscription is left in
place, since those are more likely transient than a genuinely dead
subscription.

## Model registration: notification_log has no route surface

Every other org-bind model gets registered with SQLAlchemy as a side
effect of `register_namespaces()` importing its route -> service -> model
chain. `NotificationLog` has no API surface at all — it's only touched by
the background job, which is itself only imported inside
`register_background_jobs()` and is skipped entirely under the "testing"
config. Without an explicit import, its table would never be added to
`db.metadatas["org"]` in tests or by Alembic autogenerate. Added a small
`register_org_only_models()` helper (mirroring the existing
`register_shared_models()` pattern for the default bind) called
unconditionally from `create_app()`.

## Deferred (documented, not blocking)

- No retry/backoff for a failed send — a transient failure just waits for
  the account's next win to try again.
- No admin-facing visibility into notification delivery (counts, failure
  rates) — would fit naturally into HAP-29's analytics epic instead of
  being bolted onto this ticket.
- The 1-minute poll interval is a flat constant, not configurable per
  environment — fine for this app's scale, but worth revisiting if it
  ever needs to run across many more orgs than today.
