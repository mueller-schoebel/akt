# Draw Frontend Implementation

## Übersicht

Die Draw-Funktionalität ermöglicht das Durchführen und Verwalten von Tombola-Auslosungen im Frontend.

## Implementierte Komponenten

### 1. Types (`src/types/draw.ts`)

Definiert alle TypeScript-Typen für die Draw-Funktionalität:

- `DrawAssignment` - Einzelne Zuweisung (Item → Gewinnnummer → Tag)
- `DrawStatistics` - Statistiken über die Auslosung
- `DrawResultsDetail` - Detaillierte Ergebnisse mit Assignments und Statistiken
- `DrawResult` - Komplettes Auslosungs-Ergebnis inkl. Metadaten
- `DrawRequest` - Request-Parameter für Auslosung (force flag)
- `DrawListResponse` - Liste aller Auslosungen

### 2. Service (`src/services/drawService.ts`)

REST API Service mit folgenden Methoden:

- `executeDraw(year, request?)` - Auslosung durchführen (POST /api/draws/{year})
- `getLatestDraw(year)` - Neueste Auslosung abrufen (GET /api/draws/{year}/latest)
- `getAllDraws(year)` - Alle Auslosungen abrufen (GET /api/draws/{year}/all)
- `getDrawById(drawId)` - Spezifische Auslosung abrufen (GET /api/draws/id/{drawId})

**Wichtig**: Alle URLs verwenden das `/api/` Präfix!

### 3. Komponente (`src/components/Draw/DrawManagement.tsx`)

Haupt-UI-Komponente mit folgenden Features:

#### Features

- ✅ **Auslosung starten** - Button zum Durchführen einer neuen Auslosung
- ✅ **Force-Modus** - Bestätigungsdialog bei bereits existierender Auslosung
- ✅ **Statistik-Anzeige** - Cards mit Gesamt-Items, Zuweisungen, Gewinner-Anzahl
- ✅ **Tagesübersicht** - Grid mit Zuweisungen pro Tag (1.-24. Dezember)
- ✅ **Detaillierte Tabelle** - Alle Assignments mit Item, Gewinnnummer, Tag, Block
- ✅ **Fehlerbehandlung** - User-freundliche Fehlermeldungen
- ✅ **Loading States** - Spinner während API-Calls
- ✅ **Empty State** - Anzeige wenn noch keine Auslosung durchgeführt

#### UI-Struktur

```text
DrawManagement
├── Header (Titel + "Auslosung starten" Button)
├── Alerts (Fehler, Warnings, Force-Confirm)
├── DrawResult (wenn vorhanden)
│   ├── DrawInfo (ID, Datum)
│   ├── Statistics (Cards: Total Items, Assigned, Winners)
│   ├── DaysGrid (24 Tage-Karten mit Item-Count)
│   └── AssignmentsTable (Detaillierte Liste)
└── NoDrawState (wenn keine Auslosung vorhanden)
```

### 4. Styles (`src/components/Draw/DrawManagement.css`)

Vollständiges Styling mit:

- Responsive Grid-Layout
- Moderne Card-Designs
- Hover-Effekte
- Mobile-optimiert (Breakpoint bei 768px)
- Konsistente Farbpalette (Grau-Töne mit blauen Akzenten)

## Integration in App.tsx

Neuer Tab "Auslosung" mit TrophyOutlined Icon wurde hinzugefügt:

```tsx
{
  key: 'draw',
  label: <span><TrophyOutlined /> Auslosung</span>,
  children: <DrawManagement />,
}
```

## API-Endpoints

| Methode | Endpoint                   | Beschreibung                  |
| ------- | -------------------------- | ----------------------------- |
| POST    | `/api/draws/{year}`        | Auslosung durchführen         |
| GET     | `/api/draws/{year}/latest` | Neueste Auslosung abrufen     |
| GET     | `/api/draws/{year}/all`    | Alle Auslosungen abrufen      |
| GET     | `/api/draws/id/{drawId}`   | Spezifische Auslosung abrufen |

**Authentifizierung**: Alle Endpoints benötigen JWT-Token (keine Admin-Rolle erforderlich).

## Workflow

### 1. Erste Auslosung

1. User wählt Jahr aus (YearSelector)
2. Navigiert zum "Auslosung" Tab
3. Klickt auf "Auslosung starten"
4. System führt Auslosung durch
5. Ergebnisse werden angezeigt

### 2. Erneute Auslosung (Force)

1. User klickt auf "Auslosung starten"
2. System erkennt existierende Auslosung
3. Bestätigungsdialog wird angezeigt
4. User bestätigt mit "Ja, neu auslosen"
5. Neue Auslosung überschreibt alte
6. Aktualisierte Ergebnisse werden angezeigt

### 3. Ergebnisse ansehen

1. User navigiert zu "Auslosung" Tab
2. Neueste Auslosung wird automatisch geladen
3. User kann Statistiken und Details einsehen

## Fehlerbehandlung

- **Keine Items**: `"No items found for year {year}. Cannot execute draw."`
- **Ungültiges Jahr**: `"Year {year} not found in YearContext."`
- **Bereits existiert**: Force-Bestätigungsdialog
- **Netzwerkfehler**: Generische Fehlermeldung
- **404 (keine Auslosung)**: Empty State wird angezeigt

## Testing

Lokaler Dev-Server:

```bash
cd App/Frontend
npm run dev
# → http://localhost:3000
```

Build-Check:

```bash
npm run build
```

## Abhängigkeiten

- React 19
- TypeScript 5.9
- Vite 7
- Ant Design (Icons: TrophyOutlined)
- apiService (zentraler HTTP-Client)
- YearContext (aktives Jahr)

## Dateien

```text
App/Frontend/src/
├── types/
│   └── draw.ts                           # TypeScript Types
├── services/
│   └── drawService.ts                    # API Service
├── components/
│   └── Draw/
│       ├── DrawManagement.tsx            # Haupt-Komponente
│       └── DrawManagement.css            # Styles
└── App.tsx                               # Integration (neuer Tab)
```

## Nächste Schritte (Optional)

- [ ] Export-Funktion für Auslosungsergebnisse (CSV/PDF)
- [ ] Auslosungs-Historie mit Vergleichsansicht
- [ ] Filter/Suche in Assignments-Tabelle
- [ ] Gewinner-Benachrichtigungen
- [ ] Druckansicht für Gewinnerliste

## Bekannte Limitierungen

- Keine Pagination bei sehr vielen Assignments (akzeptabel für 24 Tage)
- Kein Löschen von einzelnen Auslosungen (by design - immutable)
- Keine Echtzeit-Updates (muss manuell neu geladen werden)
