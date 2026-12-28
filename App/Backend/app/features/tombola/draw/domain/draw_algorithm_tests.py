"""Test utilities for draw algorithm development."""

from datetime import datetime

# 1. Das Datum im Format 'YYYY-MM-DD'
datum_string = "2025-11-28"

# 2. Den String in ein datetime-Objekt umwandeln
# Der Formatcode '%Y-%m-%d' entspricht 'YYYY-MM-DD'
datum_objekt = datetime.strptime(datum_string, "%Y-%m-%d")

# 3. Den Tag als int extrahieren
# Die Eigenschaft '.day' gibt den Tag des Monats als int zurück
extrahiertes_tag = datum_objekt.day

print(f"Ursprüngliches Datum: {datum_string}")
print(f"Extrahierter Tag (int): {extrahiertes_tag}")

# ---

# 4. Ein neues Datum erstellen, um den Tag zu ersetzen
# Nehmen wir an, Sie möchten den Tag durch den 15. ersetzen.
neuer_tag_int = 15

# Den Tag des ursprünglichen datetime-Objekts ersetzen
# Die Methode .replace(day=...) gibt ein NEUES datetime-Objekt zurück
neues_datum_objekt = datum_objekt.replace(day=neuer_tag_int)

# 5. Das neue Datum optional wieder in einen String konvertieren
neues_datum_string = neues_datum_objekt.strftime("%Y-%m-%d")

print(f"Neuer Tag (int): {neuer_tag_int}")
print(f"Neues Datum (datetime-Objekt): {neues_datum_objekt}")
print(f"Neues Datum (String): {neues_datum_string}")
