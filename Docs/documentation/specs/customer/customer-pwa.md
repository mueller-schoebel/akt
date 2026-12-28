# Customer PWA Spec (Happy Advent — Projektpraktikum PP3)

<!-- MAX_LINES_IGNORE -->

This document specifies the customer-facing Progressive Web App ("Happy Advent") developed by the Projektpraktikum team as an extension of AdventskalenderTombola. For team/process logistics (roster, sprint cadence, risk assessment), see `ProjectPraktikum/project-charter.md`. For overall architectural integration, see `Docs/documentation/strategy/pp-team-integration.md`.

---

## 1. Goals & Scope Boundaries

- **Inform & Notify Only:** The Customer PWA is **not** a prize redemption execution platform; it is strictly an **information, tracking, and notification hub** for buyers.
- **Dedicated Customer Portal:** Provide a modern, mobile-first Progressive Web App under `/kunde/<org_slug>` replacing legacy WordPress embeds.
- **Two-Tiered Tracking (Observe vs. Authenticate):**
  - **Guest Mode (Unauthenticated):** Buyers can "observe" winning numbers numerically without entering a claim secret UUID (stored locally in `localStorage`).
  - **Account Mode (Authenticated):** Authenticates calendar ownership via the unique `claim_secret` UUID (printed/QR) for cloud sync, push alerts, and delivery proposals.
- **Multi-Org Support:** A single global customer account manages observed/authenticated calendar codes across multiple organizations.
- **Print Shop Export:** Backend generates UUID claim secrets during calendar creation and exports Excel files (`Number, UUID, QR_URL`) for print shops.
- **Address Snapshots & Change Workflow:** Freezes delivery address snapshots on `draw_assignments` on win assignment; subsequent customer address/fulfillment edits are submitted to organizers as pending change requests (`pending_change_request`).

---

## 2. System Architecture & Data Model

### 2.1 Multi-Org & Decoupled Account Model (Native Backend Alignment)

The data model extends the existing SQLAlchemy backend models (`customer`, `winning_number`, `draw_assignments`, `delivery_methods`) in an additive, backwards-compatible manner.

```mermaid
erDiagram
    customer {
        int id PK
        string first_name
        string last_name
        string email
        string phone
        string street
        string city
        string postal_code
        string portal_account_id FK "NEW: Nullable Link to Global PWA Account"
    }

    winning_number {
        int id PK
        int customer_id FK "Mandanten-Kunde in Org Schema"
        int number
        int year
        string claim_secret "NEW: UUID for Print Shop & Claim Auth"
    }

    draw_assignments {
        int id PK
        int draw_result_id FK
        int item_id FK
        date draw_date
        int winning_number
        string status "EXISTING: offen | verteilt | problem"
        string delivery_method "EXISTING: Versand | Abholung"
        text address_snapshot "NEW: Snapshot of delivery address at win time"
        json pending_change_request "NEW: Customer proposed address/fulfillment update"
    }

    customer_account {
        uuid account_id PK "NEW: Global Customer Account"
        string email
        string password_hash
        string first_name
        string last_name
        string phone
        string street
        string city
        string postal_code
        datetime created_at
        datetime updated_at
    }

    customer_account ||--o{ customer : "optional PWA link (0..n)"
    customer ||--o{ winning_number : "owns"
    winning_number ||--o{ draw_assignments : "wins prize"
```

1. **Standalone Org Schema (`customer` & `winning_number`):**
   - The existing `Customer` entity in each organization's schema remains self-contained.
   - Organizers can create, import, and manage customers offline/manually without requiring a PWA account (`portal_account_id = NULL`).
2. **Global PWA Identity (`customer_account`):**
   - Created when a buyer registers in the Customer PWA.
   - Serves as a single login across all organizations.
3. **Additive PWA Link (`portal_account_id`):**
   - When a PWA customer authenticates a winning number (`winning_number`), the backend links the corresponding Org `customer` record to their `portal_account_id`.
4. **Prize Tracking on `draw_assignments`:**
   - Reuses existing backend fields: `status` (`"offen"`, `"verteilt"`, `"problem"`) and `delivery_method` (`"Versand"`, `"Abholung"`).
   - Adds `address_snapshot` and `pending_change_request` directly to `draw_assignments`.

---

## 3. Core Workflows & Feature Concepts

### 3.1 Print Shop Export Pipeline (UUID Generation)

- During calendar creation in the Organizer Backend, the system automatically generates a unique `claim_secret` (UUID) for each ticket number (`winning_number`).
- **Excel/CSV Export for Print Shop:** The organizer downloads an Excel file containing `(WinningNumber, ClaimSecret_UUID, QR_Code_URL)` to send directly to the commercial printer.

### 3.2 Guest Mode ("Observe") vs. Account Mode ("Authenticate")

| Feature | Guest Mode (Unauthenticated) | Account Mode (Authenticated) |
| :--- | :--- | :--- |
| **Verification Required** | Numeric number only (No UUID required) | Numeric number + `claim_secret` (UUID / QR-Scan) |
| **Purpose** | Quick personalized "observe" list on single device | Full ownership tracking, cloud sync, push alerts |
| **Storage** | Local browser `localStorage` | Cloud database (`customer_account`) |
| **Migration Flow** | N/A | Upon registration, guest numbers are prompted for UUID authentication to sync. |

### 3.3 Door Grid UI Symbolism (`🎁`)

- Redundant save icons (`💾`) are removed.
- **Gift Symbol (`🎁`):** Displayed on calendar doors (1–24) for days where at least one of the user's observed/authenticated numbers has won a prize.
- Clicking a door reveals the winning prize details from `draw_assignments`.

### 3.4 Address Snapshots & Change Approval Workflow

1. **Win Address Snapshot:** When a prize is won/assigned in `draw_assignments`, the customer's current address is frozen into `draw_assignments.address_snapshot`.
2. **Customer Change Proposals:** If a customer updates their address or preferred delivery method in the PWA after win assignment, it is submitted to `draw_assignments.pending_change_request`.
3. **Organizer Approval:** In the Organizer Admin Backend, organizers see pending change requests and can:
   - **Accept:** Updates `draw_assignments.address_snapshot` and `delivery_method`.
   - **Reject:** Retains existing snapshot (e.g. if shipping label was already dispatched).

---

## 4. User Stories & Acceptance Criteria

### Epic 1: Öffentliche Kalender-Ansicht (WordPress-Ersatz)

#### US-1.1: Öffentlicher Kalender & Tagesgewinne

- **Als** unangemeldeter Besucher
- **Möchte ich** den Adventskalender für ein gewähltes Jahr aufrufen und geöffnete Türchen (1–24) einsehen
- **Damit ich** ohne Registrierung erfahren kann, welche Gewinne und Sponsoren gezogen wurden.
- **Akzeptanzkriterien:**
  1. Jahr-Umschalter lädt jeweilige Jahresdaten.
  2. Zukünftige Türchen ($N > \text{heute}$) sind gesperrt.
  3. Geöffnete Türchen ($N \le \text{heute}$) zeigen Sponsoren, Preise und gezogene Gewinnnummern aus `draw_assignments`.
  4. Keine Nieten-Darstellung und keine Anzeige personenbezogener Daten.

---

### Epic 2: Code-Beobachtung & Tresor ("Einlösen" & "Beobachtete Codes")

#### US-2.1: Gewinncode ohne Login beobachten (Gast-Modus)

- **Als** unangemeldeter Kalenderkäufer
- **Möchte ich** meine Gewinnnummer rein numerisch eingeben und auf meine lokale Beobachtungsliste setzen
- **Damit ich** ohne Konto eine personalisierte Kalenderansicht auf meinem Handy sehe.
- **Akzeptanzkriterien:**
  1. Eingabe erfordert nur die Gewinnnummer (kein UUID-Secret nötig).
  2. Speicherung erfolgt lokal in `localStorage`.
  3. Das Türchen-Raster zeigt ein Geschenk-Symbol (`🎁`) an Tagen, an denen beobachtete Codes gewonnen haben.

#### US-2.2: Codes mit UUID authentifizieren (Konto-Modus)

- **Als** angemeldeter Kundenkonto-Inhaber
- **Möchte ich** meine Gewinnnummer mit dem Verifizierungscode (UUID / QR-Scan) in meinem Konto registrieren
- **Damit** meine Kalender fälschungssicher verknüpft werden und geräteübergreifend synchron bleiben.
- **Akzeptanzkriterien:**
  1. Registrierung erfordert Gewinnnummer + `claim_secret` (UUID).
  2. QR-Code-Scan befüllt beide Felder automatisch.
  3. Nach Registrierung stehen Cloud-Sync, Push-Mitteilungen und Status-Tracking zur Verfügung.

---

### Epic 3: Gewinn-Tracking & Orga-Fulfillment Workflow

#### US-3.1: Gewinn-Status verfolgen & Lieferart vorschlagen

- **Als** Gewinner
- **Möchte ich** den Status meines Gewinns in `draw_assignments` einsehen (`offen`, `problem`, `verteilt`) und eine bevorzugte Lieferart vorschlagen
- **Damit ich** über die Gewinnabwicklung informiert bleibe.
- **Akzeptanzkriterien:**
  1. Statusanzeige aus `draw_assignments.status`: `offen` (In Bearbeitung), `problem` (Klärung), `verteilt` (Erfolgreich geliefert/abgeholt).
  2. Auswahl der bevorzugten Lieferart aus den `delivery_methods` der Org (z.B. `Versand`, `Abholung`).
  3. Bei nachträglicher Änderung von Adresse oder Lieferart wird ein `pending_change_request` an `draw_assignments` übermittelt.
  4. (HAP-44) Solange ein Gewinn `offen` ist, wird die Lieferart per „Versandart speichern“ direkt übernommen; danach nur per „Änderung beantragen“ mit Bestätigungsdialog. Offene Anfragen zeigen „alt → neu“ samt Datum und können zurückgezogen werden (`DELETE …/assignments/<org_slug>/<id>/change-request`). Bei `verteilt` ist keine Änderung mehr möglich (`draw_assignment.already_distributed`).
  5. (HAP-44) Eine bevorzugte Lieferart (`customer.preferred_delivery_method`) kann beim Registrieren einer Gewinnnummer und jederzeit im Konto gesetzt werden (`GET/PUT …/account/delivery-preference/<org_slug>`). Sie wird bei neuen Ziehungen als Default übernommen (sofern für das Jahr konfiguriert) und beim Speichern direkt auf alle noch `offen`en Gewinne angewendet.

#### US-3.2: Adress-Snapshot & Orga-Bestätigung (Organisator)

- **Als** Veranstalter-Administrator
- **Möchte ich** Adressänderungen von Gewinnern als Vorschlag prüfen und per Klick annehmen oder ablehnen können
- **Damit** versendete Pakete nicht an veraltete Adressen geschickt werden oder bereits gedruckte Etiketten gültig bleiben.
- **Akzeptanzkriterien:**
  1. Bei Gewinnzuordnung wird ein Adress-Snapshot in `draw_assignments.address_snapshot` eingefroren.
  2. Nachträgliche Kundenänderungen erscheinen im Admin-Backend als `pending_change_request`.
  3. Admin kann Anfragen mit "Annehmen" (Snapshot überschreiben) oder "Ablehnen" bearbeiten.
  4. (HAP-44) Offene Anfragen sind im Ziehungs-Tab sichtbar: Hinweisbanner mit Anzahl, Filter „Änderungsanfragen: Nur offene“ und Spalte „Änderungsanfrage“ (alt → neu, Adresse, Datum).

---

### Epic 4: Druckerei-Export & Demo-Modus

#### US-4.1: Druckerei Excel-Export für UUID-Verifizierung

- **Als** Veranstalter-Administrator
- **Möchte ich** beim Erstellen einer Kalenderserie eine Excel/CSV-Datei für die Druckerei herunterladen
- **Damit** die Druckerei Gewinnnummern und QR-Codes mit UUIDs auf die physischen Kalender drucken kann.
- **Akzeptanzkriterien:**
  1. Export-Format: `Gewinnnummer; Claim_Secret_UUID; QR_Code_URL`.
  2. Automatische Generierung der `claim_secret` UUIDs im Backend.

#### US-4.2: Demo-Präsentationsmodus für Reviews

- **Als** Administrator / Präsentator
- **Möchte ich** für Demo-Organisationen das simulierte Datum per Datumsslider verstellen können
- **Damit ich** das Öffnen von Türchen und Ziehungen jederzeit vorführen kann.
- **Akzeptanzkriterien:**
  1. Datumsslider in Demo-Orgs schaltet `CalendarClock` live von Tag 1 bis 24.
  2. Resettbar auf das echte Tagesdatum (`simulated_date: null`).

---

### Epic 5: Analytics & Reporting (Org-Admin & Superadmin)

#### US-5.1: Organisation-Analytics Dashboard

- **Als** Organisations-Administrator
- **Möchte ich** Metriken über registrierte PWA-Kunden, Claim-Quoten und den Fulfillment-Status sehen
- **Damit ich** den Fortschritt der Gewinnverteilung und Kunden-Engagement analysieren kann.
- **Akzeptanzkriterien:**
  1. Übersicht über PWA-Registrierungen vs. Papier-Kunden.
  2. Fulfillment-Verteilung aus `draw_assignments.status` (% *offen*, % *problem*, % *verteilt*).
  3. Aufschlüsselung der gewählten Lieferarten aus `draw_assignments.delivery_method`.
  4. (HAP-44) Kachel „Offene Anfragen“: Anzahl offener Änderungsanfragen (jahresbezogen) und Kontaktänderungen (org-weit), mit Sprung in den gefilterten Ziehungs-Tab.

#### US-5.2: Superadmin Plattform-Analytics

- **Als** System-Superadmin
- **Möchte ich** plattformweite Metriken zu Kundenkonten, Traffic und Push-Abonnenten sehen
- **Damit ich** das Wachstum und die Auslastung der Plattform überwachen kann.
- **Akzeptanzkriterien:**
  1. Metriken zu Gesamtzahl `customer_account`, Cross-Org Kunden Quote.
  2. Anzahl aktiver Web Push & Mobile Push Abonnenten.

---

## 5. Non-Functional Requirements

- **Security & Privacy:** Public endpoints must never expose buyer PII. Claims require UUID secret verification.
- **PWA Capabilities:** Service Worker caching, Web Push & Mobile Push triggers, installable manifest.
- **Deployment Path:** Deployed under sub-path `/kunde/<org_slug>` on the main domain.
- **Demo Reset:** `CalendarClock` override must be resettable (`PUT` with `simulated_date: null`).
