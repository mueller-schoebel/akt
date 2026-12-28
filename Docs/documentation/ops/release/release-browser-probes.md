# Browser-Proben für Release-Block B (Security/Auth)

Die Proben führt ein Mensch aus. Zugangsdaten bleiben beim Menschen; in Dateien, Chats und PR-Texten
stehen nur die Platzhalter `<…>`. Die Proben 1 und 2 sind rein lesend und laufen auch auf Prod. Die
Proben 3 und 4 nur auf der Testumgebung.

Ausführung: Die Snippets laufen in der DevTools-Konsole. Mit dem Playwright-Tool `browser_evaluate`
werden sie als Funktion übergeben, etwa `async () => { … }`.

## 1) Kein Token im localStorage, nur `csrf_refresh_token` sichtbar

Auf der Admin-Seite, eingeloggt, in der Konsole:

```js
({
  tokenLikeKeys: Object.entries(localStorage).filter(([, v]) => String(v).startsWith('eyJ')).map(([k]) => k),
  storageKeys: Object.keys(localStorage),
  visibleCookies: document.cookie.split(';').map((c) => c.split('=')[0].trim()).filter(Boolean),
})
```

Erwartung: `tokenLikeKeys` ist `[]` (JWTs beginnen mit `eyJ`). `visibleCookies` enthält nur
`csrf_refresh_token`; das Refresh-Cookie ist HttpOnly und deshalb für JavaScript unsichtbar.

## 2) Service Worker aktiv

```js
navigator.serviceWorker.getRegistrations().then((regs) =>
  regs.map((r) => ({ scope: r.scope, script: r.active?.scriptURL ?? null })))
```

Erwartung: eine Registrierung mit `scope` `/` und `script` auf `/sw.js`. Eine leere Liste ist nur
richtig, wenn der Kill-Switch aktiv ist (`VITE_SW_KILL_SWITCH=true`, dann entfernt sich `/sw.js` selbst).
Nach einem Deploy die Seite einmal neu laden.

## 3) Rechte-Matrix mit Bearer-Token, ohne Cookies (nur Testumgebung)

Vorbereitung:

- Zwei Testbenutzer anlegen: `<NUTZER_R>` mit nur `reports:read`, `<NUTZER_RW>` mit `reports:read` und
  `customers:read`. Die Rechte setzt der Admin über die Oberfläche oder per
  `PUT /api/auth/users/<id>/permissions` mit `{"features": ["reports:read", "customers:read"]}`
  (die vollständige Zielliste).
- Anmeldung in einem **privaten Fenster**, pro Benutzer genau ein Login (Rate-Limit: 5 pro 15 min und IP).
  Das Access-Token gilt 15 Minuten.

Helfer und Anmeldung, in der Konsole des privaten Fensters:

```js
const api = async (method, path, token, body) => {
  const r = await fetch(path, {
    method,
    credentials: 'omit', // keine Cookies: nur der Bearer-Token zählt
    headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const json = await r.json().catch(() => ({}))
  return [r.status, json.error_code ?? null]
}
const login = (username, password) =>
  fetch('/api/auth/login', {
    method: 'POST',
    credentials: 'omit',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  }).then((r) => r.json()).then((j) => j.access_token)
const tokenR = await login('<NUTZER_R>', '<PASSWORT_R>')
const tokenRW = await login('<NUTZER_RW>', '<PASSWORT_RW>')
```

Proben:

```js
[
  await api('GET', '/api/customers', tokenR),
  await api('GET', '/api/customers', tokenRW),
  await api('DELETE', '/api/customers/999999999', tokenRW),
]
```

| Probe | Erwartung | Bedeutung |
|---|---|---|
| `GET /api/customers` mit `<NUTZER_R>` | `[403, 'auth.feature_permission_required']` | Kein Recht auf den Bereich |
| `GET /api/customers` mit `<NUTZER_RW>` | `[200, null]` | Positivkontrolle: das Recht wirkt |
| `DELETE /api/customers/999999999` mit `<NUTZER_RW>` | `[403, 'auth.write_permission_required']` | Nur Lese-, kein Schreibrecht |

Die dritte Probe schreibt nichts. Hätte das Schreibrecht gegriffen, käme eine 404 für die nicht
existierende ID. Das Schema der Antwort ist `error_code` auf oberster Ebene.

Warum `DELETE` und nicht `POST`: Bei Requests mit validiertem Body prüft flask-restx den Body vor der
Rechteprüfung. Ein ungültiger Body würde dann 400 statt 403 liefern. `DELETE` hat keinen Body.

## 4) Selbständerung über den Admin-Endpunkt ist blockiert (nur Testumgebung)

Anmeldung als Admin im privaten Fenster. Die eigene ID steht in `GET /api/auth/profile` (Antwortfeld
`user.id`; bei Abweichung die Antwort prüfen).

```js
await api('PUT', '/api/auth/users/<ADMIN_ID>', tokenAdmin, { email: 'probe-selbst@example.com' })
```

Erwartung: `[400, 'user.self_credentials_via_profile']`. Die Adresse muss gültig sein: Der Validator lehnt Domains wie `.invalid` ab, bevor der Guard greift. Kommt `200` zurück, ist der Guard nicht wirksam:
die E-Mail des Admins sofort zurücksetzen und den Befund als Ticket anlegen. Ein anderer Fehlercode
(zum Beispiel eine Validierung) heißt: Body und Reihenfolge prüfen, die Probe nicht auf Prod wiederholen.

## Protokoll

Jede Probe mit erwartetem und tatsächlichem Ergebnis, Datum und Umgebung in den Abschnitt „Geprüft“ des
Release-PRs. Tokens, Passwörter und Cookie-Werte gehören nicht ins Protokoll.
