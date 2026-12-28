# HAP-43: "New door open" notification as a second type — design

Extends HAP-43's notification preferences (originally one on/off flag for
the "you won" push from HAP-28) with a second, independently toggleable
notification type: a daily push when the calendar's door for the day opens.

## Preferences: one column per type, not a table

`CustomerAccount.notifications_enabled` is renamed to `notify_on_win`, and
`notify_on_door_open` is added next to it (migration `e7b3c1d95f24`,
default bind). The first version's service docstring said to revisit the
single flag once a second type exists. A dedicated `NotificationPreference`
table is still more than needed: the set of types is small and fixed, and
every type needs its own trigger code anyway. Revisit if types ever become
configurable data instead of code.

Defaults:

- `notify_on_win` stays **on**. It's the notification a customer who turns
  on push expects.
- `notify_on_door_open` is **off** (opt-in). Up to 24 pushes per season is
  far more than a customer implicitly agreed to by allowing push for wins.

`GET/PUT .../account/notification-preferences` now returns and accepts
`{"notify_on_win": bool, "notify_on_door_open": bool}`. `PUT` is a partial
update: an omitted field stays unchanged, and an empty body fails with
`notification_preferences.empty_update`. Only the Customer PWA calls this
endpoint, so the contract change ships in the same PR as the PWA change.

## Send time: both types from 09:00 org-local time

Before this change, the win push went out on the first 1-minute poll after
the day changed, which is just after midnight. Both types now wait until
`NOTIFICATION_SEND_HOUR` (default `9`) in `NOTIFICATION_TIMEZONE` (default
`Europe/Berlin`).

- **"At or after", not "exactly at":** a tick missed because of a restart or
  outage catches up later the same day. During a live demo, moving
  CalendarClock's date slider in the daytime still pushes on the next tick
  (HAP-28 AC3). `NotificationLog` keeps it at most once per day per type.
- **"Today" is the org-local date** (`datetime.now(ZoneInfo(...)).date()`), not
  the server's `date.today()`. In a UTC container, 00:00–01:00/02:00 Berlin
  time would otherwise still resolve to the previous day. A simulated
  CalendarClock date still takes precedence.

## Recipients and de-duplication

A day has a door when the org has at least one `DrawAssignment` with that
`draw_date`. On days without a door, nothing is sent and nothing is claimed,
so a draw that runs later the same day is still picked up.

- **Win push:** same as HAP-28, sent to the distinct accounts behind today's
  winning numbers.
- **Door-open push:** every account linked to the org through
  `CustomerAccountOrgLink` (that is, it has claimed at least one ticket
  there) with `notify_on_door_open` on. A winner who also has
  `notify_on_win` on is skipped, because the win push already says a new
  door is open. A winner who turned win pushes off but door pushes on still
  gets the door push.
- The deep link goes to `/kunde/{orgSlug}` (PublicCalendarScreen). The
  payload is German-only for the same reason as the win push, which has no
  per-recipient locale.

## Idempotency: claimed per (org, day, type)

`NotificationLog` gains `notification_type` (`win` | `door_open`), and the
unique constraint moves from `notified_date` to
`(notified_date, notification_type)` (migration `f2a8d4c61e37`, org bind;
existing rows are backfilled as `win`). Both types are claimed with the
same insert-and-commit-before-sending pattern as HAP-28, independently, so
a worker losing one claim, or a crash while sending one type, can't
swallow the other.

## Deferred

- The send hour is global, not per organization.
- No per-device or per-organization door-open preference. The flag applies
  to every org the account is linked to.
- The PWA's KontoScreen toggles still don't reflect whether this device has
  an active push subscription. That opt-in lives in MyPrizesScreen's banner
  (HAP-27).
