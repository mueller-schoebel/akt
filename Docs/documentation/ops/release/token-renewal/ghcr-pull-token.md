# GHCR_PULL_TOKEN

Der Token ist ein Lese-Login für die Container-Registry `ghcr.io`. Er liegt nicht als GitHub-Secret,
sondern als Host-Login: Der Test-Host und der Produktions-Host melden sich mit `docker login` an und
ziehen die Images mit dieser Anmeldung. Läuft der Token ab, schlägt `docker pull` auf dem Host fehl.

| Eigenschaft | Wert |
|---|---|
| Typ | Klassischer Personal Access Token mit Scope `read:packages` (nur Lesen) |
| Laufzeit | ca. 90 Tage |
| Ort | Host-Login auf dem Test- und dem Produktions-Host (Docker-Konfiguration des Benutzers, nicht im Repo) |
| Register | `expiry` mit dem Datum aus der Token-Liste, siehe unten. Bis dahin `unset`. |

**Offen, nicht im Repo dokumentiert:** Benutzer auf jedem Host, GitHub-Login des Token-Eigentümers,
Name des Images und das Skript oder Compose-File, das den Pull ausführt. Diese Angaben vor dem
ersten Erneuern hier ergänzen und im Register den Verantwortlichen prüfen.

## Erzeugen

1. GitHub, Settings, Developer settings, Personal access tokens, Tokens (classic), Generate new token.
2. Scope `read:packages` anhaken. Laufzeit 90 Tage. Keine anderen Scopes.
3. Den Token nicht kopieren und nicht in Chat, Issue oder Commit einfügen.

## Ablegen

Auf jedem Host, als der Benutzer, der die Images zieht. Der Token wird über die Eingabe gelesen, nicht
als Argument, damit er nicht in der Shell-Historie oder der Prozessliste landet:

```
docker login ghcr.io -u <GITHUB-LOGIN> --password-stdin
```

Danach den Token einfügen und mit Strg+D abschließen. Docker speichert die Anmeldung in der
Konfiguration des Benutzers (`~/.docker/config.json` oder Credential-Helper). Diese Datei nicht
kopieren, nicht sichern ohne Schutz und nicht ins Repo legen.

## Rotieren

Reihenfolge wichtig: erst auf allen Hosts neu anmelden, dann den alten Token widerrufen.

1. Neuen Token erzeugen (siehe oben).
2. Auf dem Test- und Produktions-Host: `docker logout ghcr.io`, dann `docker login` wie oben.
3. Auf beiden Hosts einen Pull testen, z. B. `docker pull <IMAGE>` mit dem offenen Image-Namen.
4. Alten Token unter Tokens (classic) widerrufen.
5. Im Register das Datum eintragen, siehe unten. Per PR nach `dev`.
6. Workflow `Token expiry check` manuell starten und das Erinnerungs-Issue schließen.

## Register aktualisieren

Das Feld `expiry` in `.github/token-register.yml` für `GHCR_PULL_TOKEN` steht in Anführungszeichen:

```
    expiry: "2027-03-01"
```

Das Datum zeigt die Token-Liste bei GitHub unter „Expires on“, nicht selbst rechnen.
Solange das Datum fehlt, bleibt `expiry: unset`. Der Workflow öffnet dann ein Erinnerungs-Issue, bis ein
Datum oder `none` steht. `none` nur, wenn der Token tatsächlich nicht abläuft.
