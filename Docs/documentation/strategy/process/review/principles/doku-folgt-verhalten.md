---
slug: doku-folgt-verhalten
status: observed
---
# Kommentare, Swagger-Texte und Specs werden mit dem Verhalten geändert

**Warum besser:** Veraltete Kommentare und API-Doku beschreiben ein falsches Bedrohungsmodell; Leser verlassen sich bei Sicherheitscode besonders auf sie.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-15 · 293854c6 (PR #578, AT-285) · Nach der Verhaltensänderung standen Kommentare/Swagger-Text mit falschem Threat-Model im Code; Texte und Auth-Spec wurden angepasst. · discovery
- 2026-12-07 · PR #1037 · Auth-Spec beschrieb den Fall token_revoked in der Grace-Zeit mit unverändertem Cookie nicht und wich vom Verhalten ab; Spec und bekannte Grenzen angepasst. · discovery
- 2026-12-09 · PR #1075 (#1069) · Die Wertebereichsänderung von `principal_type` ("admin" entfällt) und fragile Zeilenverweise im Katalog waren nicht als Breaking Change für Log-Konsumenten ausgewiesen; Katalog ergänzt, Verweise auf Funktionsnamen. · discovery
- 2026-12-28 · PR #142 · Doku, die nur Rollen nennt, die eine Funktion wirklich erreichen, beschreibt das tatsächliche Berechtigungsmodell (Korrektur im PR vorgesehen) · discovery
