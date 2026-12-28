<!-- MAX_LINES_IGNORE: implementation plan with file/line inventory and PR sequence, kept as one file for traceability -->
# Kunden-PWA: Tokens aus localStorage in HttpOnly-Cookie (Umsetzungsplan)

Status: **PR 1 und PR 2 umgesetzt** (Backend, Vertrag: [`customer-session.md`](customer-session.md)),
**PR 3 umgesetzt** (PWA-Client, inklusive der Altlasten-Bereinigung beim Start, die ursprünglich für PR 4
geplant war). PR 4 offen: nur noch Backend (alter `/logout`, Body-`refresh_token`) und E2 (Access-Token
15 min). PR 2 und PR 3 gehen gemeinsam nach `main` (PO-Entscheidung). Refs #996 (Audit-Finding F-7,
Ursprung #971).
Maintainer-Entscheidung vom 2026-12-07: Umbau auf ein HttpOnly-Refresh-Cookie nach dem Muster der
Admin-App (AT-285/AT-326). Was in diesem Dokument als **Proposal – to be confirmed by maintainer**
markiert ist, ist ein Vorschlag und noch nicht entschieden.

Grundlagen: [`authentication.md`](../platform/auth/authentication.md) (Admin-Auth: Rotation,
Reuse-Detection, CSRF, Grace-Window), [`customer-pwa.md`](customer-pwa.md),
[`pp-team-integration.md`](../../strategy/pp-team-integration.md) (Commit-Scope `pwa`).

## 1. Ist-Zustand

### 1.1 Kernbefund: Der Refresh-Token wird nie zum Refreshen benutzt

Die PWA hat **keinen Silent Refresh** und das Backend **keinen Kunden-Refresh-Endpunkt**. Der
30-Tage-Refresh-Token liegt trotzdem in localStorage. Er wird nur gebraucht, damit `KontoScreen` ihn beim
Logout zur Revocation mitschicken kann. Die tatsächliche Sitzung endet nach etwa 1 Stunde, wenn der
Access-Token abläuft. Daraus folgt:

- Der Umbau verschiebt nicht nur den Speicherort. Er fügt **eine neue Fähigkeit** hinzu: Sitzungen werden
  per Cookie verlängert, mit Rotation. Kunden bleiben danach länger als eine Stunde eingeloggt. Das ist ein
  UX-Gewinn, vergrößert aber auch die Angriffsfläche, wenn es falsch gebaut wird.
- Bestehende localStorage-Sitzungen leben ohnehin höchstens 1 h. Ein erzwungenes Neu-Login kostet die
  Nutzer also praktisch nichts (§5).

### 1.2 Frontend (App/CustomerPWA)

| Datei | Zeilen | Verhalten |
| --- | --- | --- |
| `src/utils/authSession/authSession.ts` | 9–11, 24–28 | localStorage-Keys `customer-pwa:auth-token`, `customer-pwa:account-email`, `customer-pwa:refresh-token`; `removeStoredSession()` |
| `src/utils/authSession/authSession.ts` | 37–44, 52–56 | `readStoredToken()` verwirft abgelaufene Tokens; `endSessionForToken()` beendet die Sitzung bei einem 401 |
| `src/hooks/useAuthToken/useAuthToken.ts` | 39–45, 63–78 | Liest und schreibt alle drei Keys (Refresh-Token: Z. 72) |
| `src/hooks/useAuthToken/useAuthToken.ts` | 47–61 | Mehr-Tab-Sync über das `storage`-Event und ein eigenes Event (`AUTH_TOKEN_CHANGED_EVENT`) |
| `src/hooks/useAuthToken/useAuthToken.ts` | 97–128 | Harter Logout, sobald der Access-Token abläuft (`exp`), kein Refresh |
| `src/utils/authorizedFetch/authorizedFetch.ts` | 21–33 | Setzt `Authorization: Bearer` und ruft bei 401 `endSessionForToken` auf |
| `src/services/customerAccountService/customerAccountService.ts` | 112–123, 135–146 | `register`/`login` lesen `access_token` und `refresh_token` aus dem Body |
| `src/services/authLogoutService/authLogoutService.ts` | 24–32 | `POST /api/public/customer-portal/account/logout`, Body `{refresh_token}` |
| `src/screens/KontoScreen/KontoScreen.tsx` | 64–70 | Logout: Push-Abmeldung, Server-Revoke (best effort), `clearToken()` |
| `src/screens/KontoScreen/KontoScreen.tsx` | 76–79 | Nach Kontolöschung nur `clearToken()` |
| `src/components/AppHeader/AppHeader.tsx` | 47, 98 | Logout-Link ruft **nur `clearToken()`**, ohne Server-Revoke |
| `src/sw.ts` | 61–71 | `pushsubscriptionchange` ist ein No-op, weil der Service Worker den localStorage-JWT nicht lesen kann |
| `vite.config.ts` | 15, 19–25, 77–98 | `base: '/kunde/'` nur in Production, in Dev `/`; `registerType: 'autoUpdate'`, injectManifest; Dev/Preview-Proxy `/api` |

Etwa 30 Dateien (Screens, Hooks, Services) reichen `accessToken` als Parameter durch (`grep -rl
"useAuthToken\|authorizedFetch\|accessToken" App/CustomerPWA/src`). Die PWA nutzt `fetch`, kein axios, und
kann keinen Code aus `App/Frontend/src/shared` importieren (keine Aliase, eigenes Paket).

### 1.3 Backend

| Datei | Zeilen | Verhalten |
| --- | --- | --- |
| `app/core/config/constants.py` | 165–169 | `CUSTOMER_ACCESS_TOKEN_EXPIRES = 1h`, `CUSTOMER_REFRESH_TOKEN_EXPIRES = 30d`, Kommentar „PWA has no silent refresh“ |
| `app/features/membership/auth/domain/token_issuance.py` | 17–58 (Kunden-Zweig 35–40) | `generate_tokens`: Kunden-Tokens bekommen **kein** `fid` und **kein** `auth_time` |
| `app/features/membership/auth/domain/token_issuance.py` | 82–92 | Kunden-Claims: `principal_type=customer_account`, keine E-Mail, `tv` |
| `app/features/membership/customer_account/api/routes.py` | 43–87 | `register`/`login` geben `{access_token, refresh_token, account}` im Body zurück (10/min Rate-Limit) |
| `app/features/membership/customer_account/api/api_models.py` | 39–46 | `auth_tokens_response` mit `refresh_token` |
| `app/features/membership/customer_account/api/logout_routes.py` | 26–59 | Revoked den Access-Token nach `jti` und optional den Refresh-Token aus dem Body (`revoke_encoded_token`) |
| `app/core/shared/utils/customer_account_auth.py` | 11–41 | `customer_account_required` = `@jwt_required()` plus `principal_type`-Prüfung |
| `app/core/shared/utils/auth.py` | 66–87 | `get_current_principal()` liefert für Kunden-Tokens **bewusst `None`**. Deshalb lehnt `/api/auth/refresh` Kunden ab. |
| `app/core/shared/utils/principal_lookup.py` | 78–90 | Kunden-Principal wird pro Request geladen, `tv` (token_version) wird geprüft |
| `app/core/config/app_factory_helpers.py` | 154–160 | Namespaces `/api/public/customer-portal`, `…/account`, `…/account/push` |

Admin-Muster, das als Vorlage dient:

| Datei | Zeilen | Inhalt |
| --- | --- | --- |
| `app/core/config/config.py` | 79–94 | Globale `JWT_*`-Cookie-Konfiguration: `refresh_token_cookie`, `Path=/api/auth`, CSRF-Cookie `csrf_refresh_token` mit `Path=/`, `SameSite=Strict`, `Secure`, `JWT_COOKIE_CSRF_PROTECT=True` |
| `app/features/membership/auth/api/auth_cookies.py` | 20–25 | `_refresh_cookie_max_age()` liest die globale 7-Tage-Laufzeit |
| `app/features/membership/auth/api/auth_cookies.py` | 28–68 | Antwort-Helfer, die Cookies setzen bzw. löschen |
| `app/features/membership/auth/api/auth_cookies.py` | 71–100 | `decode_refresh_cookie_for_logout()`: manuelles `decode_token(encoded, csrf_value=…)` |
| `app/features/membership/auth/api/routes.py` | 123–151 | `/api/auth/refresh` (`@jwt_required(refresh=True, locations=["cookies"])`) |
| `app/features/membership/auth/api/routes.py` | 154–187 | `/api/auth/logout` |
| `app/features/membership/auth/domain/token_rotation.py` | 16–60+ | Rotation; `user_id` wird nur aus `organization_id` abgeleitet (Z. 45) |
| `app/features/membership/auth/domain/token_family.py` | 26–120 | `revoke_family`, `revoke_session_tokens` (Z. 71: nur `user_id`), `handle_refresh_reuse`; `_refresh_lifetime()` (Z. 83) liest die **globale** 7-Tage-Laufzeit |
| `app/features/membership/auth/domain/token_blacklist_model.py` | – | Spalten `customer_account_id` (FK, CASCADE) und `family_id` existieren schon |
| `App/Frontend/src/shared/services/api/apiService/tokenRefresh.ts`, `refreshRace.ts` | – | Single-Flight, Web Lock `advent-auth-refresh`, abgelehntes Cookie wird nie erneut gesendet, 15-s-Aufgabe (#862) |

Bestätigt: flask-jwt-extended setzt den `csrf`-Claim für **alle** Tokens, weil `JWT_COOKIE_CSRF_PROTECT`
global gilt (`jwt_manager.py:519`). Kunden-Refresh-Tokens tragen ihn also schon heute.

### 1.4 Infrastruktur

- `App/Caddyfile` Z. 25–36: `/kunde/*` geht an `advent-customer-pwa` (`handle_path`), Z. 38–54: `/api/*` geht
  an das Backend. PWA und API sind in Production **same-origin**, CORS spielt dort keine Rolle.
- Dev: Der Vite-Proxy leitet `/api` weiter (`changeOrigin`). Aus Browsersicht ist das ebenfalls same-origin.
  `JWT_COOKIE_SECURE` ist in Development/Testing aus.
- Service Worker: nur Precache (`precacheAndRoute`), keine Runtime-Routen für `/api`. `skipWaiting()` plus
  `autoUpdate`. Ein offenes altes Bundle läuft trotzdem bis zum nächsten Reload weiter.

## 2. Zielarchitektur

### 2.1 Token-Transport

| | Heute | Ziel |
| --- | --- | --- |
| Access-Token | Body, gespeichert in localStorage, 1 h | Body, **nur im Speicher**, Laufzeit siehe E2 |
| Refresh-Token | Body, gespeichert in localStorage, 30 d, unbenutzt | **HttpOnly-Cookie**, rotiert bei jeder Nutzung, nie im Body |
| CSRF | – | Double-Submit: JS-lesbares CSRF-Cookie, Header `X-CSRF-TOKEN`; das Backend vergleicht ihn mit dem `csrf`-Claim im signierten Refresh-Token |
| Session-Restore | localStorage lesen | Beim Start `POST …/session/refresh`, nur wenn das CSRF-Cookie existiert |

### 2.2 Cookies: eigene Namen, Pflicht wegen Same-Origin

Admin-App und PWA laufen auf **derselben Origin** (`/` und `/kunde/`). Die `JWT_*`-Cookie-Konfiguration
von flask-jwt-extended ist global. Würde der Kundenpfad `set_refresh_cookies()` oder
`@jwt_required(refresh=True, locations=["cookies"])` wiederverwenden, überschriebe ein Kunden-Login im
selben Browser das CSRF-Cookie der Admin-App (`csrf_refresh_token`, `Path=/`). Mit gleichem Pfad träfe es
sogar das Refresh-Cookie. Deshalb gilt:

| Cookie | Name (Proposal) | Attribute |
| --- | --- | --- |
| Refresh | `customer_refresh_token` | `HttpOnly`, `Secure` (über `JWT_COOKIE_SECURE`), `SameSite=Strict`, host-only (kein `Domain`), `Path=/api/public/customer-portal/account/session`, `Max-Age` = Kunden-Refresh-Laufzeit |
| CSRF | `customer_csrf_refresh_token` | nicht HttpOnly, sonst gleiche Flags, `Path=/` (siehe E4) |

- Die Cookies werden **manuell** gesetzt (`response.set_cookie`). Den CSRF-Wert liefert
  `flask_jwt_extended.get_csrf_token(encoded)`. Die Prüfung läuft über `decode_token(encoded, csrf_value=header)`,
  dasselbe Muster wie `decode_refresh_cookie_for_logout()`.
- Neues Modul `app/features/membership/customer_account/api/customer_auth_cookies.py` mit Helfern analog zu
  `auth_cookies.py`. Max-Age kommt aus `CUSTOMER_REFRESH_TOKEN_EXPIRES`, nicht aus `JWT_REFRESH_TOKEN_EXPIRES`.
- `customer_csrf_refresh_token` endet auf den Admin-Namen `csrf_refresh_token`. Der Admin-Parser ist
  verankert (`csrfTokenService.ts:10–12`: `split('; ')` plus `startsWith`) und liest das Kunden-Cookie
  deshalb nicht. Der PWA-Parser muss genauso verankert sein, nie `includes`/`indexOf` auf `document.cookie`.
  Ein Test sichert das in beiden Richtungen ab. Wer das Risiko ganz vermeiden will, wählt einen Namen
  ohne dieses Suffix, z. B. `cpwa_csrf`.
- Header-Name `X-CSRF-TOKEN` wie in der Admin-App. Der Header gilt pro Request, eine Kollision ist ausgeschlossen.

### 2.3 Endpunkte (Proposal – to be confirmed by maintainer, E3)

Alle Endpunkte liegen unter `/api/public/customer-portal/account`:

| Methode, Pfad | Neu oder geändert | Verhalten |
| --- | --- | --- |
| `POST /login`, `POST /register` | geändert | Body `{access_token, account}`, zusätzlich Set-Cookie für Refresh und CSRF |
| `POST /session/refresh` | **neu** | Liest nur das Cookie und verlangt `X-CSRF-TOKEN`. Rotiert und antwortet mit `{access_token, account?}` plus neuem Cookie. Rate-Limit analog Admin. |
| `POST /session/logout` | **neu** | Logout per Cookie plus CSRF, optional mit Bearer. Revoked die Tokens und die Familie, löscht die Cookies. Semantik wie `/api/auth/logout`. |
| `POST /logout` | Übergang | Bleibt bis PR 4 kompatibel (Bearer plus optional Body-`refresh_token`). Danach entfernen oder auf `/session/logout` umleiten. |

Begründung für den eigenen Unterpfad `session/`: Das Cookie geht so nur an zwei Endpunkte und nicht an alle
Konto-Routen (Claims, Push, DSAR …). Login und Register dürfen ein Cookie mit fremdem Pfad setzen. Die
Alternative `Path=/api/public/customer-portal/account` funktioniert auch, ist aber breiter.

Der Refresh-Handler kann `@jwt_required` nicht nutzen (falscher Cookie-Name) und muss deshalb **explizit**
alles prüfen, was der Decorator sonst übernimmt. Am besten bündelt eine Funktion
`verify_customer_refresh_cookie()` diese Prüfungen:

1. Signatur und `exp` (`decode_token`)
2. `type == "refresh"` und `principal_type == "customer_account"`
3. CSRF-Header gleich `csrf`-Claim, sonst 401 `auth.csrf_invalid`
4. `fid` vorhanden, sonst 401 `auth.token_invalid`. Damit sind **alte Kunden-Refresh-Tokens ohne Familie**
   ausgesperrt (siehe §6.2).
5. Blocklist (`TokenBlacklist.is_revoked(jti, fid)`). Bei Treffer folgt `handle_refresh_reuse`.
6. Principal laden, inklusive `tv`-Prüfung. Am besten wird `principal_lookup` wiederverwendet, nicht dupliziert.
7. Absolute Sitzungsdauer über `auth_time`, Fehler `auth.session_expired`

Die Fehlercodes sind dieselben wie in der Admin-App (`auth.token_revoked`, `auth.csrf_invalid`,
`auth.session_expired`, `auth.token_invalid`, `auth.token_missing`). Es entstehen keine neuen Codes, also
auch keine neuen Übersetzungen. Gibt es doch einen neuen Code, kommt er nach AGENTS.md §5 in beide
Locale-Dateien. Die Log-Events (`jwt.refresh_reuse` usw.) bleiben dieselben. Ein Feld
`principal_type` hilft beim Alerting.

### 2.4 Rotation und Familien: wiederverwenden, keine neue Tabelle

Vorschlag: `token_blacklist`, `token_family.py` und `token_rotation.py` **wiederverwenden**. Die Tabelle hat
schon `customer_account_id` (FK, `ON DELETE CASCADE`) und `family_id`, die Familienmarker
(`token_type='family'`, `jti = fid`) brauchen keinen Principal. Nötige Änderungen:

1. `generate_tokens` (`token_issuance.py:35–40`): Auch Kunden-Tokens bekommen `fid` und `auth_time`.
2. **Laufzeit pro Principal-Typ.** `_refresh_lifetime()` (`token_family.py:83`) und
   `_refresh_cookie_max_age()` (`auth_cookies.py:20`) liefern heute global 7 Tage. Bei 30 Tage gültigen
   Kunden-Tokens liefe der Familienmarker nach 7 Tagen ab. Danach entfernt der Cleanup ihn, und
   **nicht rotierte Geschwister-Tokens einer widerrufenen Familie würden wieder gültig.** Lösung: Eine
   Funktion `refresh_lifetime_for(claims)` (Kunde → `CUSTOMER_REFRESH_TOKEN_EXPIRES`, sonst Config) wird in
   `revoke_family`-Aufrufen, `revoke_session_tokens` und `handle_refresh_reuse` verwendet.
3. `rotate_refresh_token` (`token_rotation.py:45`) und `revoke_session_tokens` (`token_family.py:71`):
   Zusätzlich zu `user_id` wird `customer_account_id` übergeben, wenn
   `principal_type == "customer_account"`. Sonst fehlt in Revocation-Zeilen der Bezug zum Kunden, und das
   CASCADE beim Löschen greift nicht.
4. Absolute Sitzungsdauer: eigene Konstante bzw. Config `CUSTOMER_SESSION_MAX_AGE` (E2).
5. Docstrings und Kommentare, die „org/super-admin only“ sagen, werden angepasst
   (`handle_refresh_reuse`, `generate_tokens`, `constants.py:165`).

**Migrationsbedarf: voraussichtlich keiner.** Eine Alembic-Migration wird nur nötig, falls sich bei der
Umsetzung herausstellt, dass

- `token_type` (`String(10)`) einen neuen Wert braucht (nicht vorgesehen) oder
- für Kunden-Familien eine Auswertung nach Principal nötig ist, die der Marker ohne
  `customer_account_id` nicht hergibt.

Das muss der Maintainer bestätigen (E6). Eine eigene Tabelle `customer_token_family` bringt keinen
Mehrwert und verdoppelt die Logik des Blocklist-Callbacks. Abgelehnt.

### 2.5 PWA-Client

- **Token-Store im Speicher**: Ein neues Modul (z. B. `src/utils/authSession/tokenStore.ts`) ersetzt die
  localStorage-Primitive. `useAuthToken` liest daraus, die API des Hooks bleibt möglichst stabil:
  `accessToken`, `setToken`, `clearToken`. `refreshToken` fällt weg. Damit ändern sich die ~30
  Aufrufer kaum.
- **Refresh-Logik** (E5): Port von `tokenRefresh.ts`/`refreshRace.ts` auf `fetch`, mit
  - Single-Flight (ein laufender Refresh pro Tab),
  - Web Lock `customer-pwa-auth-refresh` (nicht derselbe Name wie im Admin, damit sich die Apps nicht
    gegenseitig blockieren),
  - „abgelehntes CSRF-Cookie nie erneut senden“, inklusive 15-s-Aufgabe,
  - lokales Session-Ende ohne Logout-Request, wenn der Refresh die Sitzung als tot erweist (#1039).
- **`authorizedFetch`**: Bei 401 mit `auth.token_expired` genau einmal Refresh, dann einmal Retry. Erst ein
  gescheiterter Refresh beendet die Sitzung. Proaktiver Refresh kurz vor `exp`, z. B. 60 s vorher. Dadurch
  ersetzt **Refresh statt Logout** den Ablauf-Timer in `useAuthToken.ts:97–128`. `visibilitychange` bleibt
  als Auslöser erhalten.
- **App-Start**: Gibt es `customer_csrf_refresh_token`, wird refresht. Bis dahin zeigen geschützte Screens
  einen Lade-Zustand, nicht den Login (sonst flackert die Anzeige). Ohne Cookie gilt der Gast-Zustand.
- **Mehr-Tab**: Jeder Tab hält seinen eigenen Access-Token und holt ihn beim Start per Refresh. Das
  `storage`-Event (`useAuthToken.ts:56`) verliert seine Funktion. Ersatz: ein `BroadcastChannel`
  (`customer-pwa:auth`) mit den Nachrichten `login` (andere Tabs refreshen) und `logout` (andere Tabs
  leeren ihren Speicher). Das In-Tab-Event `AUTH_TOKEN_CHANGED_EVENT` bleibt für mehrere Hook-Instanzen.
- **Logout, überall serverseitig**: `AppHeader.tsx:98` ruft heute nur `clearToken()` auf. Mit HttpOnly-Cookie
  kann JS das Cookie nicht löschen, ein Reload würde die Sitzung **still wiederherstellen**. Deshalb gehen
  alle Logout-Wege (AppHeader, KontoScreen) über einen gemeinsamen `logout()`-Helfer, der
  `POST /session/logout` mit `credentials: 'same-origin'` und CSRF-Header aufruft. Danach wird lokal
  geleert und ein Broadcast gesendet. Schlägt der Request fehl (Netzwerk/5xx), wird lokal abgemeldet und
  ein Hinweis angezeigt, dass ein Reload die Sitzung wiederherstellen kann. So verhält sich auch die
  Admin-App.
- **Kontolöschung**: Der Löschendpunkt muss in seiner Antwort die Kunden-Cookies löschen. Der Client ruft
  nach der Löschung *keinen* Logout auf, so bleibt es wie heute (`KontoScreen.tsx:76`). Als Absicherung
  liefert der Refresh-Endpunkt bei unbekanntem Principal 401 und löscht dabei die Cookies.
- **E-Mail** (E7): Proposal: Die E-Mail kommt nicht mehr in localStorage, sie steht in der Antwort von
  Login und Refresh (`account`) und wird im Speicher gehalten. Damit verschwindet das letzte
  personenbezogene Auth-Datum aus localStorage. Gast-Daten (beobachtete Codes) bleiben unverändert in
  localStorage, das sieht der Spec so vor.

### 2.6 CORS, Caddy, Dev

- **Production**: same-origin hinter Caddy. **Keine Änderung** an `CORS_ORIGINS` oder am Caddyfile nötig.
  `fetch` mit `credentials: 'same-origin'` (Default) sendet die Cookies mit. Der 308-Redirect der Legacy-Domain
  bleibt unverändert. Cookies sind host-only, auf der alten Domain gibt es also keine.
- **Dev**: Der Vite-Proxy liefert same-origin, `Secure` ist aus. Mit `SameSite=Strict` funktioniert das auf
  `localhost`. Testen, ob der Proxy das Cookie unverändert durchreicht (`changeOrigin` ändert nur den
  Host-Header, Pfad und Name des Cookies bleiben).
- **Entkoppeltes Hosting**, z. B. eine PWA auf einer anderen Domain: Das würde
  `SameSite=None; Secure`, `supports_credentials` (schon aktiv, `app/__init__.py:131`), einen expliziten
  Origin in `CORS_ORIGINS` und `credentials: 'include'` verlangen. **Nicht vorgesehen**, sollte aber als
  Einschränkung im Spec stehen.

### 2.7 Service Worker und Offline

- Der SW cacht keine API-Antworten, daran ändert sich nichts. `/api/**` darf auch künftig **nie** in
  Runtime-Caches landen, denn Set-Cookie-Antworten gehören nicht in einen Cache. Ein Test oder Kommentar in
  `sw.ts` hält das fest.
- **Offline-Start**: Der Refresh scheitert am Netzwerk. Die Sitzung gilt dann *nicht* als beendet (kein
  `clearToken`), Konto-Screens zeigen „offline“ statt Login. Gast-Funktionen laufen weiter.
- `pushsubscriptionchange` bleibt ein No-op. Ein SW kann `document.cookie` nicht lesen. `cookieStore`
  wäre nur in Chromium verfügbar und würde den CSRF-Header im SW nötig machen. Ein möglicher Folgeschritt,
  nicht Teil dieses Plans.
- **Altes Bundle nach dem Deploy**: `autoUpdate` plus `skipWaiting` aktivieren den neuen SW sofort. Eine
  offene, im Hintergrund weiterlaufende Standalone-PWA führt das alte JS aber bis zum Reload aus. Deshalb
  bleibt das Backend bis PR 4 für alte Clients kompatibel (§4).
- iOS-Standalone-PWA: Der Cookie-Speicher ist vom Safari-Tab getrennt, wie heute beim localStorage.
  Server-gesetzte HttpOnly-Cookies fallen nicht unter die 7-Tage-Löschung von ITP für script-schreibbaren
  Speicher. Das ist ein Vorteil, sollte aber auf einem echten Gerät geprüft werden (§7).

## 3. Sicherheitsanalyse

| Thema | Bewertung |
| --- | --- |
| **XSS** | Heute stiehlt XSS den Access-Token (1 h) und die E-Mail. Der Refresh-Token ist heute zwar nirgends nutzbar, wäre es aber nach Einführung des Refresh-Endpunkts per curl (er enthält den `csrf`-Claim im Klartext). Im Ziel ist der Refresh-Token per JS nicht lesbar. XSS kann im offenen Tab weiter Requests absetzen (Session Riding), aber keinen langlebigen Token exfiltrieren. Die strikte CSP bleibt die erste Verteidigung. |
| **CSRF** | Nur der Refresh- und Logout-Endpunkt akzeptieren ein Cookie. Schutz durch `SameSite=Strict` und Double-Submit gegen den signierten `csrf`-Claim. Alle anderen Kunden-Endpunkte bleiben bei Bearer-Header, sind also nicht CSRF-fähig. Der globale `JWT_TOKEN_LOCATION=["headers","cookies"]` liest nur `access_token_cookie`, das nie gesetzt wird. Ein Test sichert ab, dass `customer_refresh_token` keinen Zugriff auf `customer_account_required`-Routen gibt. |
| **Reuse-Detection** | Wird ein rotierter Token nach dem Grace-Window wieder vorgelegt, wird die ganze Familie widerrufen, inklusive Access-Tokens (`fid` im Blocklist-Lookup). Gleiches `AUTH_REFRESH_REUSE_GRACE` wie in der Admin-App. Bekannte Grenze #862 (verlorene Rotationsantwort im Mobilnetz): Bei der PWA wahrscheinlicher als in der Admin-App. Folge ist ein Re-Login, kein Sicherheitsproblem. |
| **Alte gestohlene Tokens** | Refresh-Tokens aus localStorage vor dem Umbau haben kein `fid`. Der Refresh-Endpunkt lehnt sie ab (§2.3 Punkt 4). So kann ein vor der Migration erbeuteter 30-Tage-Token nicht per curl-Cookie zum Leben erweckt werden. Das gilt nur, wenn `fid`-Tokens nie im Body ausgeliefert werden. Deshalb kommen `fid` und das Entfernen des Body-Tokens im selben PR (§4, PR 2). |
| **Logout-Semantik** | Revoked den Access-Token (Bearer, falls vorhanden), das Refresh-Cookie und die Familie, löscht die Cookies. Ein fehlender oder falscher CSRF-Header führt zu 401 ohne Revoke, aber die Cookies werden trotzdem gelöscht (wie Admin). Andere Geräte bzw. Familien bleiben eingeloggt. „Überall abmelden“ läuft über die `token_version`-Erhöhung (Passwortwechsel) und ist nicht Teil dieses Plans. |
| **Mehr-Tab** | Rotation macht das alte Cookie ungültig. Web Lock und Grace-Window verhindern Fehlalarme. Logout in einem Tab revoked die Familie, die übrigen Tabs bekommen 401, der Refresh scheitert, und sie melden sich ab. Der BroadcastChannel beschleunigt das nur. |
| **Admin- und Kunden-Sitzung im selben Browser** | Eigene Cookie-Namen und Pfade sowie eigene Web-Lock-Namen sorgen dafür, dass sich beide Sitzungen nicht stören. Ein Test deckt das ab. |
| **Laufzeit-Asymmetrie** | Familienmarker-TTL muss gleich der Kunden-Refresh-Laufzeit sein (§2.4 Punkt 2), sonst können widerrufene Sitzungen wieder aufleben. |

## 4. Aufteilung in PRs (Reihenfolge)

Jeder PR geht einzeln gegen `dev`, Commit-Scope `pwa` bzw. `security`/`auth` für Backend-Kern, im Body `Refs #996`.

**PR 1 – Backend: Laufzeiten und Kunden-Bezug in der Familienlogik (vorbereitend, ohne Verhaltensänderung)**

- `refresh_lifetime_for(claims)`, `customer_account_id` in Rotation und Revocation, `CUSTOMER_SESSION_MAX_AGE`.
- **Noch kein `fid` für Kunden-Tokens.** Das kommt erst in PR 2, zusammen mit dem Entfernen des
  Body-`refresh_token` (siehe unten).
- Tests: Familienmarker-TTL für Kunden = 30 d, Revocation-Zeilen tragen `customer_account_id`. Das
  Admin-Verhalten bleibt unverändert.
- Abwärtskompatibel: Die Body-Antworten ändern sich nicht. Bestehende Kunden-Logouts funktionieren weiter.

**PR 2 – Backend: `fid` für Kunden, Cookie-Endpunkte, kein Refresh-Token mehr im Body (ein PR)**

- `generate_tokens` setzt für Kunden `fid` und `auth_time`. `customer_auth_cookies.py`. Login und
  Register setzen die Cookies. Neu sind `POST /account/session/refresh` und `/account/session/logout`
  sowie `verify_customer_refresh_cookie()`.
- **Im selben PR fällt `refresh_token` aus dem Login/Register-Body weg** (E1, Pflicht). Der `fid`-Gate
  (§2.3 Punkt 4) schützt nur, solange **kein Refresh-Token mit `fid` jemals in localStorage landet**.
  - Würden `fid` und Body-Token getrennt ausgeliefert, speicherte jedes alte Bundle nach jedem Login einen
    30-Tage-Token mit `fid` in localStorage.
  - Ab dem Cookie-Endpunkt ließe sich ein solcher Token per curl einspielen: Der `csrf`-Claim ist im JWT
    lesbar, das Cookie setzt der Angreifer selbst.
  - Test-Deploys laufen pro Merge auf `dev`. Das Fenster gäbe es dort also auch dann, wenn `main` alles in
    einem Release bündelt.
  - Für alte Bundles ist der Wegfall kompatibel: Sie nutzen den Token nur optional für den Logout-Revoke
    (`useAuthToken.ts:71`, `authLogoutService.ts:30` prüfen auf truthy).
  - Alternative, falls der Body-Token doch bleiben muss: Ein serverseitiger Cutoff lehnt Kunden-Refresh-Tokens
    ab, deren `iat` vor dem Rollout liegt. Das ist aufwendiger und nicht empfohlen.
- Kontolöschung löscht die Cookies.
- Spec-Update: `authentication.md` Z. 20–21, 74–75, 108 (Kundenportal hat jetzt Cookie, `fid`,
  Refresh), Kommentar `constants.py:165`, Swagger-Modell `auth_tokens_response`.

**PR 3 – PWA: Cookie-Sitzung im Client**

- Token-Store im Speicher, Refresh-Logik (Port), `authorizedFetch` mit Refresh und Retry, Start-Restore,
  BroadcastChannel, gemeinsamer `logout()` (AppHeader **und** KontoScreen), Offline-Verhalten.
- Liest *keine* Tokens mehr aus localStorage und schreibt keine mehr hinein.

**PR 4 – PWA und Backend: Altlasten entfernen**

- PWA (vorgezogen in PR 3, #996): Beim Start einmalig `customer-pwa:auth-token`, `customer-pwa:refresh-token` (und je nach E7
  `customer-pwa:account-email`) löschen. Gleiches Vorgehen wie die Admin-Migration
  (`authentication.md` Z. 171). `authSession.ts`-localStorage-Code entfernen.
- Backend: Body-`refresh_token` in `/logout` und `revoke_encoded_token`-Pfad entfernen, alter `/logout`
  wird entfernt oder Alias auf `/session/logout`. Frühestens ein Release nach PR 3.

PR 1 und PR 2 können zusammengelegt werden, wenn der Reviewer das bevorzugt. Getrennt bleiben die Diffs
klein, und der Laufzeit-Fix lässt sich einzeln prüfen.

## 5. Datenmigration bestehender Sitzungen

- **Forced Re-Login: ja (Proposal – to be confirmed by maintainer, E8).** Heutige Sitzungen enden ohnehin
  nach höchstens 1 h, weil es keinen Refresh gibt. Ein Exchange-Endpunkt („localStorage-Refresh-Token
  gegen Cookie tauschen“) würde genau den Body-Refresh-Pfad wieder öffnen, den der Umbau schließen soll.
  **Kein Exchange.**
- Bis zur Abmeldung bzw. zum Ablauf behält das alte Bundle seinen 1-h-Access-Token. Der Bearer-Pfad
  bleibt unverändert gültig.
- Altlasten werden beim Start gelöscht (§4; vorgezogen in PR 3, #996). Der alte Refresh-Token muss nicht serverseitig
  revoked werden: Er hat kein `fid` und wird vom neuen Endpunkt abgelehnt, alle anderen Endpunkte lehnen
  Refresh-Tokens ohnehin ab.
- Keine DB-Datenmigration (§2.4).

## 6. Teststrategie

**Backend (pytest, ko-lokalisiert `<name>_test.py`)**

- `customer_session_routes_test.py`:
  - Login/Register setzen beide Cookies mit den richtigen Namen, Pfaden und Flags (`HttpOnly`,
    `SameSite=Strict`, `Secure` laut Config, Max-Age 30 d), kein `refresh_token` im Body.
  - Refresh: gültig → rotiert und neuer Access-Token; fehlender oder falscher CSRF-Header →
    `auth.csrf_invalid`; Token ohne `fid` → `auth.token_invalid`; Admin-Refresh-Token im Kunden-Cookie
    oder umgekehrt abgelehnt; Reuse im Grace-Window → `auth.token_revoked`, Cookies bleiben; Reuse nach
    dem Window → Familie revoked, Access-Token der Familie abgelehnt; `tv`-Erhöhung und gelöschtes Konto
    → 401 mit gelöschten Cookies; `auth.session_expired` nach `CUSTOMER_SESSION_MAX_AGE`.
  - Logout: nur Cookie, nur Bearer, beides mit unterschiedlichem `sub`; CSRF-Fehler → kein Revoke,
    Cookies trotzdem gelöscht.
- `token_family_test.py`: Marker-TTL je Principal-Typ.
- Regression: Admin-Tests (`refresh_cookie_routes_test.py`, `token_family_routes_test.py`) laufen
  unverändert grün. Kein Kunden-Cookie beeinflusst `/api/auth/*`.
- `customer_account_required`-Route mit `customer_refresh_token`-Cookie und ohne Bearer → 401.

**PWA (Vitest und MSW)**

- Token-Store, Refresh Single-Flight (N parallele 401 → ein Refresh), Retry nach Refresh,
  abgelehntes Cookie wird nicht erneut gesendet, 15-s-Aufgabe, Offline-Start erhält die Sitzung, Start
  ohne CSRF-Cookie → Gast.
- Logout aus AppHeader und KontoScreen ruft `/session/logout` auf. Ein Netzwerkfehler meldet trotzdem
  lokal ab und zeigt den Hinweis.
- localStorage enthält nach Login keinen Token mehr (Assertion auf `localStorage.length`/Keys), und die
  Altlasten-Bereinigung beim Start funktioniert.
- Vorhandene Tests `useAuthToken.test.ts` und `authorizedFetch.test.ts` werden umgebaut, nicht gelöscht.

**E2E (Playwright, `App/CustomerPWA/src/**/e2e`)**

- Login → Reload → weiterhin eingeloggt (Restore per Cookie); Logout → Reload → ausgeloggt; zwei Tabs:
  Logout in Tab A → Tab B ausgeloggt; Admin- und Kunden-Login im selben Browser-Kontext stören sich nicht.

**Manuell (Testprotokoll nach `ticket-test-protocol`)**

- iOS Safari Standalone und Android Chrome installiert: Einstieg per QR-Scan bzw. externem Link und per
  Push-Klick. Wird das `SameSite=Strict`-Cookie beim ersten Refresh nach einer Cross-Site-Navigation
  gesendet?
- Mobilnetz-Abbruch während eines Refreshs (#862).

## 7. Risiken

| Risiko | Gegenmaßnahme |
| --- | --- |
| Cookie-Kollision mit der Admin-App auf derselben Origin | Eigene Namen und Pfade (§2.2), E2E-Test mit beiden Sitzungen |
| Manuelle Cookie-Prüfung vergisst eine Prüfung, die `@jwt_required` sonst übernimmt | Checkliste §2.3 als eine Funktion plus Negativtests pro Prüfung |
| Familienmarker läuft vor dem Token ab (7 d gegen 30 d) | `refresh_lifetime_for(claims)` (§2.4) plus Test |
| Stilles Wiederherstellen nach einem rein clientseitigen Logout (AppHeader) | Ein gemeinsamer Server-Logout für alle Wege (§2.5) |
| `SameSite=Strict` nach Cross-Site-Einstieg (QR, Push) auf WebKit | Manueller Gerätetest. Fallback `Lax` nur für den Refresh-Cookie (E4). |
| Verlorene Rotationsantwort im Mobilnetz führt zu häufigeren Re-Logins (#862) | Akzeptiert wie in der Admin-App. Eine Backend-Lösung bleibt bei #862. |
| Duplizierte Refresh-Logik in zwei Frontends driftet auseinander | E5: Port mit Querverweis-Kommentar oder gemeinsames Paket |
| Altes Bundle läuft nach dem Deploy weiter | Backend bleibt bis PR 4 kompatibel. PR 4 frühestens ein Release später. |
| Projektpraktikum ist beendet (2026-10-27), kein Team mehr für die PWA | Der Maintainer übernimmt Umsetzung und Review. CODEOWNERS ist informativ. |

## 8. Offene Entscheidungen für den Maintainer

Alle Punkte: **Proposal – to be confirmed by maintainer.**

| # | Frage | Vorschlag |
| --- | --- | --- |
| E1 | `refresh_token` aus dem Login/Register-Body entfernen, und zwar im selben PR, der Kunden-Tokens `fid` gibt? | **Praktisch erzwungen: ja, in PR 2.** Sonst landen `fid`-Tokens in localStorage, die sich per curl gegen den Cookie-Endpunkt einspielen lassen. Einzige Alternative ist ein `iat`-Cutoff auf dem Server. |
| E2 | Laufzeiten für Kunden: Access, Refresh, absolute Sitzungsdauer | Access **15 min** (wie Admin, jetzt mit Silent Refresh), Refresh **30 d** rotierend, absolute Sitzungsdauer `CUSTOMER_SESSION_MAX_AGE` **30 d**. Option für mehr Komfort: 90 d. |
| E3 | Cookie-Pfad bzw. Endpunkt-Layout | Unterpfad `/api/public/customer-portal/account/session` mit `refresh` und `logout`. Alternative: `Path=/…/account`. |
| E4 | CSRF-Cookie-Pfad und SameSite | CSRF-Cookie `Path=/`, beide Cookies `Strict`. `/kunde` als Pfad würde in Dev (Base `/`) nicht funktionieren und bringt bei gleicher Origin keine echte Isolation. Fallback `Lax` nur nach negativem Gerätetest. |
| E5 | Refresh-Logik: Port in die PWA oder gemeinsames Paket mit der Admin-App? | Port (fetch-basiert, ~150 Zeilen) mit Verweis auf `tokenRefresh.ts`. Ein gemeinsames Paket lohnt erst bei einer dritten Nutzung. |
| E6 | DB: `token_blacklist` wiederverwenden, keine Migration? | Ja, wiederverwenden, keine Migration. |
| E7 | E-Mail weiterhin in localStorage? | Nein. Sie kommt aus der Login- und Refresh-Antwort (`account`) und wird im Speicher gehalten. |
| E8 | Forced Re-Login für bestehende Sitzungen in Ordnung? | Ja. Sitzungen enden heute ohnehin nach ≤ 1 h, deshalb kein Exchange-Endpunkt. |
| E9 | Severity von F-7 nach Triage | medium bestätigen. Der Refresh-Token ist heute praktisch tot, der Access-Token (1 h) und die E-Mail sind das reale Risiko. |
