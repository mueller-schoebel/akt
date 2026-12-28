# Testprotokoll — <kurzer Titel, z. B. "Issues in On dev" oder "Nachtest der Findings aus YYYY-MM-DD"> (dev, noch nicht auf main)

| | |
|---|---|
| **Datum** | YYYY-MM-DD |
| **Tester** | Claude Code (Playwright MCP, visuelle Prüfung) |
| **Build** | `<branch>` @ `<short-sha>` (`<git describe>`), lokal via `<start command backend>` (Backend :5000) + `<start command frontend>` (Frontend :5173) |
| **Umgebung** | <lokale DB/Container, die liefen>; Login über **"<Login-Weg>"** (<Rolle>) |
| **Viewports** | Desktop 1440×900, Mobile 390×844 |
| **Ticketquelle** | Projekt-Board, Status `On dev`, Feld Projekt = <PROJECT> → N Issues |
| **Werkzeug** | Playwright MCP <oder: Chrome DevTools MCP, falls Playwright belegt war — Grund nennen> |

Screenshots: [`screenshots/`](screenshots/)

## 1. Ergebnisübersicht

| Ticket | Titel | Ergebnis | Methode |
|---|---|---|---|
| AT-XXX | <Titel> | ✅ Bestanden | visuell |
| AT-XXX | <Titel> | ⚠️ mit Befund | visuell |
| AT-XXX | <Titel> | ✅ Bestanden (statisch) | Code-Check |
| AT-XXX | <Titel> | ⏸️ nicht prüfbar | — |

Legende: ✅ bestanden · ⚠️ mit Befund · ⏸️ nicht prüfbar

**Fazit:** <ein bis zwei Sätze: alles bestanden? neue Befunde? frühere Findings bestätigt behoben?>

## 2. Befunde

<Nur befüllen, wenn es tatsächlich Befunde gibt. Pro Befund ein Abschnitt:>

### BUG-N — <Kurzbeschreibung> (AT-XXX) · Schwere: <niedrig|mittel|hoch> · <Status>

- **Schritte:** <wie reproduziert>
- **Erwartet:** <Soll-Verhalten>
- **Ist:** <Ist-Verhalten, inkl. Fehlermeldung/Response-Code falls vorhanden>
- **Reproduziert:** <Nx>
- **Ursache (Hinweis):** <falls bekannt, Datei/Zeile>
- **Screenshot:** ![Beschreibung](screenshots/NN-name.png)

## 3. Detailergebnisse je Ticket

### AT-XXX — <Titel> ✅

<Was geprüft wurde, kurz. Screenshot(s) direkt eingebettet:>

![Beschreibung](screenshots/NN-name.png)

### AT-XXX — <Titel> ✅ (statisch)

<Code-Check-Begründung, z. B. grep-Ergebnis oder Testlauf, kein Screenshot nötig.>

## 4. Nebenwirkungen des Tests

- <z. B. Testdaten angelegt/geändert in der Demo-Org, nicht persistente Auswirkung auf reguläre Daten>
- <Prozesse, die für den Testlauf gestartet und wieder beendet wurden>

## 5. Empfehlung / nächste Schritte

<z. B.: keine Blocker, Issues bleiben in On dev bis Release auf main; oder: Befund X muss vor Release gefixt werden.>
