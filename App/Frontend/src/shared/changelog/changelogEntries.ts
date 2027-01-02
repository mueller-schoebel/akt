/**
 * Curated "what's new" entries shown on the Dashboard (AT-139).
 *
 * Written in plain language for non-technical organizers — NOT auto-generated
 * from commit messages or CHANGELOG.md (those are for developers: scoped,
 * hash-linked, and full of internal-only changes). Add one entry per
 * user-facing feature or fix as part of the PR that ships it; a CI check on
 * PRs into `main` (.github/workflows/tests.yml's require-changelog-entry job)
 * flags PRs with feat:/fix: commits that didn't touch this file, as a nudge
 * — it can't judge content quality, only that an entry was added.
 *
 * Ordered newest first. Keep entries short: one sentence title, one sentence
 * description, both languages.
 */

/** One curated, non-technical "what's new" entry shown on the Dashboard. */
export interface ChangelogEntry {
  /** ISO date (YYYY-MM-DD) the change shipped. */
  date: string
  /** Whether this is a new capability or a fix to existing behavior. */
  type: 'feature' | 'fix'
  title: { de: string; en: string }
  description: { de: string; en: string }
}

export const changelogEntries: ChangelogEntry[] = [
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Ein Doppelklick legt nichts mehr doppelt an',
      en: 'A double click no longer creates things twice',
    },
    description: {
      de: 'Während des Speicherns zählt nur der erste Klick, und die Lösch-Abfrage lässt sich jetzt direkt mit der Tastatur beantworten.',
      en: 'While saving, only the first click counts, and the delete question can now be answered with the keyboard right away.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Keine überflüssige Rückfrage nach dem Speichern',
      en: 'No leftover question after saving',
    },
    description: {
      de: 'Die Frage „Änderungen verwerfen?“ verschwindet jetzt von selbst, wenn das Speichern inzwischen fertig ist.',
      en: 'The question "Discard changes?" now goes away by itself once saving has finished.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Bedienung mit der Tastatur und besser lesbare Fehler',
      en: 'Keyboard operation and easier to read errors',
    },
    description: {
      de: 'Gewinnzahlen und Notizen zur Ziehung lassen sich jetzt auch mit der Tastatur bearbeiten, mehr Felder haben einen Namen für Vorleseprogramme, und Fehlertexte sind kontrastreicher.',
      en: 'Winning numbers and draw notes can now be edited with the keyboard, more fields have a name for screen readers, and error texts have more contrast.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Lösch-Abfragen sagen, was passiert',
      en: 'Delete questions say what happens',
    },
    description: {
      de: 'Vor dem Löschen stehen jetzt der Name und die Folgen da, bei Kunden auch die Zahl noch nicht verteilter Gewinne; auch die Abfrage zum neuen Auslosen nennt, was verloren geht.',
      en: 'Before deleting you now see the name and the consequences, for customers also the number of prizes not yet handed out; the question before drawing again also says what is lost.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Eingaben gehen nicht mehr versehentlich verloren',
      en: 'Input is no longer lost by accident',
    },
    description: {
      de: 'Wer in einem Dialog etwas geändert hat und ihn schließt, wird erst gefragt, ob die Eingaben verworfen werden sollen.',
      en: 'If you changed something in a dialog and close it, you are now asked whether to discard your input.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Blöcke: nur Preise des gewählten Jahres und Sperre vorab sichtbar',
      en: 'Blocks: prizes of the selected year only, lock shown up front',
    },
    description: {
      de: 'Ein aufgeklappter Block zeigt nur noch die Preise des gewählten Jahres. Ist das laufende Kalenderjahr schon ausgelost, sagt die App das, statt einen neuen Block anzubieten.',
      en: 'An expanded block now lists only the prizes of the selected year. If the current calendar year has been drawn, the app says so instead of offering a new block.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Klare Meldung beim Löschen eines Spenders mit Preisen',
      en: 'Clear message when deleting a donor with prizes',
    },
    description: {
      de: 'Hat ein Spender noch Preise, sagt die App das jetzt und erklärt, was zu tun ist. Spender und Logo bleiben dabei unverändert.',
      en: 'If a donor still has prizes, the app now says so and explains what to do. The donor and the logo stay unchanged.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Menü auf dem Handy wieder erreichbar',
      en: 'Menu reachable on phones again',
    },
    description: {
      de: 'Auf schmalen Bildschirmen zeigt die Kopfzeile nur noch das Logo, damit der Menü-Knopf und der Plus-Knopf sichtbar bleiben.',
      en: 'On narrow screens the header shows only the logo, so the menu button and the plus button stay visible.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Zu hohe Gewinnzahlen werden abgelehnt',
      en: 'Winning numbers that are too high are refused',
    },
    description: {
      de: 'Eine Gewinnzahl über der höchsten Gewinnnummer des Jahres wird nicht mehr angenommen. Bereits gespeicherte zu hohe Zahlen zeigen die Jahres-Metadaten an.',
      en: 'A winning number above the highest winning number of the year is no longer accepted. Numbers already stored that are too high are shown in the year metadata.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Kundensuche bleibt erhalten',
      en: 'Customer search is kept',
    },
    description: {
      de: 'Nach dem Hinzufügen oder Entfernen einer Gewinnzahl bleibt die Suche stehen, so dass Sie beim selben Kunden weiterarbeiten können.',
      en: 'After adding or removing a winning number the search stays, so you can continue with the same customer.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Jahres-Metadaten: Fehler mit Grund',
      en: 'Year metadata: errors state the reason',
    },
    description: {
      de: 'Ist die höchste Gewinnnummer zu niedrig, steht der Grund jetzt am Feld. Lassen sich die Werte nicht laden, sehen Sie eine Fehlermeldung statt eines leeren Formulars. Der Knopf „Zurücksetzen“ ohne Wirkung entfällt.',
      en: 'If the highest winning number is too low, the reason now appears at the field. If the values cannot be loaded, you see an error instead of an empty form. The “Reset” button, which had no effect, is gone.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Deutsche Texte auch bei Browsersprache „Deutsch (Deutschland)“',
      en: 'German texts also with the browser language “German (Germany)”',
    },
    description: {
      de: 'Schaltflächen wie „Abbrechen“ erscheinen jetzt durchgehend auf Deutsch, und Vorleseprogramme erkennen die Sprache der Seite.',
      en: 'Buttons such as “Cancel” now follow the language of the page, and screen readers recognise which language it is.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Uhrzeiten stimmen wieder',
      en: 'Times are shown correctly',
    },
    description: {
      de: 'Zeitpunkte wie die Auslosung oder „Zuletzt aktualisiert“ erscheinen jetzt in Ihrer Ortszeit; bisher wurden sie ein bis zwei Stunden zu früh angezeigt.',
      en: 'Times such as the draw or “Last updated” now appear in your local time; before, they were shown one to two hours too early.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Block-Zuordnungen im Preisformular funktionieren wieder zuverlässig',
      en: 'Block assignments in the prize form work reliably again',
    },
    description: {
      de: 'Zuordnungen lassen sich wieder entfernen, auch zusammen mit einem kürzeren Verlosungszeitraum, und ein neu erstellter Block ist gleich ausgewählt. Der Schalter heißt jetzt „Alle Einheiten an einem Tag verlosen“.',
      en: 'You can remove assignments again, also together with a shorter raffle period, and a newly created block is selected right away. The switch is now called “Draw all units on one day”.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Spender-Logo lässt sich wieder löschen',
      en: 'Donor logos can be deleted again',
    },
    description: {
      de: 'Der Löschen-Knopf neben dem Logo eines Spenders reagiert wieder.',
      en: 'The delete button next to a donor logo responds again.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Freie Lose lassen sich Kunden zuordnen',
      en: 'Blank tickets can be assigned to customers',
    },
    description: {
      de: 'Ein freies Los kann jetzt direkt beim Kunden eingetragen werden; bisher wurde die Nummer als vergeben abgelehnt.',
      en: 'A blank ticket can now be entered directly for a customer; before, the number was refused as already assigned.',
    },
  },
  {
    date: '2027-01-02',
    type: 'feature',
    title: {
      de: 'Neu: Vorschau beim Verkürzen der Aufbewahrungsfrist',
      en: 'New: Preview when shortening the retention period',
    },
    description: {
      de: 'Wer die Aufbewahrungsfrist für Kunden- oder Spenderdaten verkürzt, sieht vor dem Speichern, wie viele Personen damit fällig sind, und muss die Änderung bestätigen.',
      en: 'When you shorten the retention period for customer or donor data, you see how many people are due before saving, and have to confirm the change.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Export zeigt den Grund, wenn ein Download nicht klappt',
      en: 'Exports show why a download failed',
    },
    description: {
      de: 'Große Druckerei- und QR-Code-Exporte brechen nicht mehr nach wenigen Sekunden ab. Wenn ein Download nicht möglich ist, nennt die App den Grund, zum Beispiel zu viele Exporte innerhalb einer Minute.',
      en: 'Large print-shop and QR code exports no longer stop after a few seconds. If a download is not possible, the app tells you the reason, for example too many exports within one minute.',
    },
  },
  {
    date: '2027-01-02',
    type: 'feature',
    title: {
      de: 'Mehr Hilfetexte in der App',
      en: 'More help texts in the app',
    },
    description: {
      de: 'Jahreseinstellungen, Benutzerverwaltung und Dashboard erklären jetzt mehr Felder und Zahlen über ein Hilfe-Symbol, auch auf dem Smartphone.',
      en: 'The year settings, user management, and dashboard now explain more fields and figures with a help icon, also on mobile phones.',
    },
  },
  {
    date: '2027-01-02',
    type: 'feature',
    title: {
      de: 'Die Anmeldeseite lädt schneller',
      en: 'The login page loads faster',
    },
    description: {
      de: 'Beim Öffnen der App werden weniger Daten geladen, sodass die Anmeldung früher bereitsteht.',
      en: 'Less data is loaded when you open the app, so the login is ready sooner.',
    },
  },
  {
    date: '2027-01-02',
    type: 'feature',
    title: {
      de: 'Datenauskunft für Kunden ohne interne Notizen',
      en: 'Data export for customers without internal notes',
    },
    description: {
      de: 'Ihre Notizen zu Kunden und Gewinnen sind nicht mehr Teil der Datenauskunft, ebenso wenig Gewinne aus einer wiederholten Ziehung. Das steht jetzt auch an den Notizfeldern und vor dem Export.',
      en: 'Your notes on customers and prizes are no longer part of the data export, and neither are prizes from a draw that was repeated. The notes fields and the export dialog now say so.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Abgeschaltete Kunden-App: keine Nachrichten, Löschen jetzt möglich',
      en: 'Customer app switched off: no messages, deletion now possible',
    },
    description: {
      de: 'Ist die Kunden-App für einen Verein abgeschaltet, erhalten Kunden keine Benachrichtigungen mehr. Ihre Daten bei diesem Verein können sie jetzt auch dann selbst löschen.',
      en: 'If the customer app is switched off for an organization, customers no longer get notifications. They can now delete their data at this organization themselves even then.',
    },
  },
  {
    date: '2027-01-02',
    type: 'fix',
    title: {
      de: 'Impressum aktualisiert',
      en: 'Imprint updated',
    },
    description: {
      de: 'Der Hinweis auf die EU-Plattform zur Online-Streitbeilegung ist entfernt, weil es die Plattform nicht mehr gibt.',
      en: 'The reference to the EU platform for online dispute resolution has been removed, because the platform no longer exists.',
    },
  },
  {
    date: '2027-01-01',
    type: 'fix',
    title: {
      de: 'Ziehung hält die Gewinnlimits immer ein',
      en: 'The draw always keeps the winner limits',
    },
    description: {
      de: 'Auch bei knappen Gewinnnummern gewinnt keine Nummer öfter, als die Limits für Doppel- und Dreifachgewinner erlauben. Preise bleiben nur dann ohne Gewinner, wenn die Limits keine weitere Nummer zulassen. Solche Preise stehen nicht mehr in der Versandliste und zählen in Dashboard und Auslosung nicht mehr als vergeben.',
      en: 'Even when winning numbers are scarce, no number wins more often than the limits for double and triple winners allow. Prizes only stay without a winner if the limits permit no further number. Such prizes no longer appear in the shipping list, and the dashboard and draw page no longer count them as assigned.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Neu: Excel-Import pro Organisation schaltbar',
      en: 'New: Excel import can be switched per organization',
    },
    description: {
      de: 'Super-Admins können den Excel-Import jetzt für einzelne Organisationen ein- oder ausschalten, unabhängig von der globalen Einstellung.',
      en: 'Super-Admins can now switch the Excel import on or off for single organizations, independent of the global setting.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Alle Preise eines Spenders an einem Tag verlosen',
      en: 'Draw all prizes of a donor on one day',
    },
    description: {
      de: 'Im Spenderformular gibt es einen neuen Schalter: Ist er an, werden alle Preise des Spenders gemeinsam an einem Tag verlost, ohne dass Sie einen Block anlegen müssen. Jede Einheit erhält weiterhin ihre eigene Gewinnzahl.',
      en: 'The donor form has a new switch: when it is on, all prizes of the donor are drawn together on one day, without you having to create a block. Each unit still gets its own winning number.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Links auf eine Ansicht teilen',
      en: 'Share a link to a view',
    },
    description: {
      de: 'Über einen neuen Knopf oben in der App kopieren Sie einen Link auf die aktuelle Ansicht, mit Jahr, Filtern, Sortierung und Seite. Wer die nötigen Rechte hat, sieht beim Öffnen dieselbe Ansicht. Suchbegriffe stehen in der Regel nicht im Link, weil sie Namen enthalten können.',
      en: 'A new button at the top of the app copies a link to the current view, including year, filters, sorting, and page. Anyone with the required permissions sees the same view when they open it. Search terms are usually not part of the link, because they can contain names.',
    },
  },
  {
    date: '2027-01-01',
    type: 'fix',
    title: {
      de: 'Versandliste und Admin-Ansicht zeigen dieselben Daten',
      en: 'Shipping list and admin view show the same data',
    },
    description: {
      de: 'Die Versandliste übernimmt Gewinner und Adresse jetzt genau so, wie sie in der Admin-Ansicht stehen.',
      en: 'The shipping list now takes winner and address exactly as the admin view shows them.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Nach der Ziehung eingelöste Lose sind markiert',
      en: 'Tickets claimed after the draw are marked',
    },
    description: {
      de: 'Löst ein Kunde ein Los erst in der App ein, wenn es für das Jahr schon eine Ziehung gab, sehen Sie das mit Datum in der Los- und der Kundenliste. Frühere Einlösungen sind nicht markiert.',
      en: 'If a customer claims a ticket in the app after the draw for that year, the ticket list and the customer list show this with the date. Earlier claims are not marked.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Herkunft der Kundendaten sichtbar',
      en: 'Origin of customer data visible',
    },
    description: {
      de: 'Die Kunden- und die Losliste zeigen, ob der Veranstalter oder der Kunde selbst über die App die Daten angelegt hat. Bei vielen älteren Einträgen steht „unbekannt“.',
      en: 'The customer list and the ticket list show whether the organizer or the customer created the data through the app. Many older entries show “unknown”.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Passwort zurücksetzen verlangt jetzt Ihr eigenes Passwort',
      en: 'Resetting a password now asks for your own password',
    },
    description: {
      de: 'Wenn Sie als Administrator das Passwort eines Benutzers zurücksetzen, geben Sie dafür immer Ihr eigenes aktuelles Passwort ein. Bisher war das nur bei Administrator-Konten nötig.',
      en: 'When you reset a user’s password as an administrator, you now always enter your own current password. Before, this was only needed for administrator accounts.',
    },
  },
  {
    date: '2027-01-01',
    type: 'fix',
    title: {
      de: 'Kundenkonto wird vollständig gelöscht',
      en: 'Customer accounts are deleted completely',
    },
    description: {
      de: 'Wird ein Kunde gelöscht oder löscht er seine Daten selbst in der App, wird auch sein App-Zugang gelöscht, sofern ihn kein anderer Verein mehr verwendet.',
      en: 'When a customer is deleted, or deletes their own data in the app, their app login is deleted too, unless another organization still uses it.',
    },
  },
  {
    date: '2027-01-01',
    type: 'feature',
    title: {
      de: 'Plattform-Übersicht: Kennzahlen je Verein',
      en: 'Platform overview: figures per organization',
    },
    description: {
      de: 'Die Plattform-Betreuung sieht auf der neuen Seite „Kennzahlen“, wie Vereine die App in den letzten zwölf Wochen genutzt haben, auch die Zahl der Exporte. Kleine Zahlen neuer Kunden werden nicht angezeigt.',
      en: 'On the new “Metrics” page, the platform operators see how organizations used the app over the last twelve weeks, including the number of exports. Small numbers of new customers are not shown.',
    },
  },
  {
    date: '2026-12-09',
    type: 'feature',
    title: {
      de: 'Plattform-Übersicht: Auslosungen je Monat und Vereinszahlen',
      en: 'Platform overview: draws per month and organization counts',
    },
    description: {
      de: 'Die Plattform-Betreuung sieht jetzt, wie viele Auslosungen je Monat laufen und wie viele Vereine angelegt, aktiv oder gelöscht sind. Demo-Vereine werden getrennt gezählt. Es werden nur Summen über alle Vereine gezeigt.',
      en: 'The platform operators now see how many draws run per month and how many organizations are created, active, or deleted. Demo organizations are counted separately. Only totals across all organizations are shown.',
    },
  },
  {
    date: '2026-12-09',
    type: 'feature',
    title: {
      de: 'Auslieferungen je Türchen-Tag',
      en: 'Deliveries per door day',
    },
    description: {
      de: 'Ein Balkendiagramm im Dashboard zeigt für jeden Türchen-Tag, wie viele Gewinne noch offen, schon verteilt oder problematisch sind. Die Zahlen gibt es auch als Tabelle.',
      en: 'A bar chart on the dashboard shows for each door day how many prizes are still open, already delivered, or have a problem. The figures are also available as a table.',
    },
  },
  {
    date: '2026-12-09',
    type: 'feature',
    title: {
      de: 'Kennzahlen des Jahres auf einen Blick',
      en: 'This year’s key figures at a glance',
    },
    description: {
      de: 'Das Dashboard zeigt oben, wie viele Preise und Stück Sie erfasst haben, ihren Sachwert, wie viele Stück ausgelost sind und welcher Anteil der Gewinne schon ausgeliefert ist.',
      en: 'The top of the dashboard now shows how many prizes and units you have recorded, their value, how many units have been drawn, and what share of the won prizes has been delivered.',
    },
  },
  {
    date: '2026-12-04',
    type: 'feature',
    title: {
      de: 'Administrator-Konten ändern verlangt jetzt Ihr Passwort',
      en: 'Changing administrator accounts now asks for your password',
    },
    description: {
      de: 'Wer einen Administrator anlegt, ein Konto zum Administrator macht oder bei einem Administrator das Passwort oder die E-Mail-Adresse ändert, gibt dafür sein eigenes aktuelles Passwort ein. Das schützt Administrator-Konten, falls jemand eine offene Sitzung mitbenutzt.',
      en: 'If you create an administrator, make an account an administrator, or change an administrator’s password or e-mail address, you now enter your own current password. This protects administrator accounts if someone uses an open session.',
    },
  },
  {
    date: '2026-11-22',
    type: 'fix',
    title: {
      de: 'Druckerei-Export braucht jetzt das Recht „Kunden: Bearbeiten“',
      en: 'Print-shop export now needs the “Customers: Edit” permission',
    },
    description: {
      de: 'Der Druckerei-Export und die QR-Code-Sammlung enthalten die Geheimnisse aller Lose. Wer nur das Recht „Berichte“ hat, braucht dafür jetzt zusätzlich „Kunden: Bearbeiten“.',
      en: 'The print-shop export and the QR code bundle contain the secrets of all tickets. Users who only have the “Reports” permission now also need “Customers: Edit” for them.',
    },
  },
  {
    date: '2026-09-23',
    type: 'fix',
    title: {
      de: 'Spendernamen in der Spenderliste besser lesbar',
      en: 'Donor names are easier to read in the donor list',
    },
    description: {
      de: 'Die Namensspalte der Spenderliste ist jetzt breiter, sodass auch längere Namen vollständig angezeigt werden.',
      en: 'The name column in the donor list is now wider, so longer names are shown in full.',
    },
  },
  {
    date: '2026-09-23',
    type: 'fix',
    title: {
      de: 'Preis-Anzahl und Block-Zuordnung lassen sich wieder korrigieren',
      en: 'Prize quantity and block assignment can be corrected again',
    },
    description: {
      de: 'Wenn weniger Preise eintreffen als geplant, kannst du Anzahl und Blockverteilung gemeinsam ändern und Block-Zuordnungen vollständig entfernen.',
      en: 'If fewer prizes arrive than planned, you can change the quantity and block distribution together and fully remove block assignments.',
    },
  },
  {
    date: '2026-09-23',
    type: 'fix',
    title: {
      de: 'Kein „Serverfehler“ mehr nach längerer Pause',
      en: 'No more “server error” after a long break',
    },
    description: {
      de: 'Wenn du eine Weile nichts getan hast, funktioniert die Anwendung beim Weiterarbeiten wieder – ein Neustart ist nicht mehr nötig.',
      en: 'After being idle for a while, the app now just keeps working when you come back – no restart needed.',
    },
  },
  {
    date: '2026-09-23',
    type: 'fix',
    title: {
      de: 'Handy-Ansicht: Aufklappen, Sortieren und stabile Formulare',
      en: 'Mobile view: expanding, sorting and stable forms',
    },
    description: {
      de: 'Auf dem Handy lassen sich Blöcke mit ihren Preisen aufklappen, Listen sortieren, und Formulare behalten beim Drehen des Geräts ihre Eingaben.',
      en: 'On mobile you can expand blocks to see their prizes, sort lists, and forms keep your input when you rotate the device.',
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Verschiedene Preise und Einzelpreise getrennt ausgewiesen',
      en: 'Distinct prizes and individual prizes shown separately',
    },
    description: {
      de: 'In der Auslosungs-Statistik und der Organisationsübersicht siehst du jetzt beides: wie viele verschiedene Preise es gibt und wie viele Einzelpreise insgesamt.',
      en: 'The draw statistics and the organization overview now show both: how many distinct prizes exist and how many individual prizes in total.',
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Alle Neuerungen durchsuchen, filtern und sortieren',
      en: 'Browse, filter and sort all updates',
    },
    description: {
      de: 'Über „Alle anzeigen“ im Dashboard siehst du jetzt die komplette Liste der Neuerungen – nach Art gefiltert, durchsuchbar und nach Datum sortierbar.',
      en: 'Use “View all” on the dashboard to see the complete list of updates – filtered by type, searchable and sortable by date.',
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Übersichtlichere Einstellungen und neues Kopfmenü',
      en: 'Clearer settings and a new header menu',
    },
    description: {
      de: 'Einstellungen sind jetzt mit Erklärungen und Vorschau gegliedert; Design, Sprache und Abmelden findest du im Menü oben rechts.',
      en: 'Settings now come with explanations and a preview; theme, language and logout live in the menu at the top right.',
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Neu: Website und Logo der Spender in Liste und Excel-Export',
      en: 'New: Donor website and logo in the list and Excel export',
    },
    description: {
      de: 'Die Spenderliste zeigt jetzt die Website an, und der Druck-Layout-Export enthält Website und Logo des jeweiligen Spenders.',
      en: 'The donor list now shows the website, and the print layout export includes the donor’s website and logo.',
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Neu: Logo für Spender hochladen',
      en: 'New: Upload a logo for donors',
    },
    description: {
      de: 'Spendern kann jetzt ein Logo und eine Website hinterlegt werden; das Logo erscheint in der Spenderliste sowie bei der Preisvergabe.',
      en: "A logo and website can now be added to a donor's record; the logo shows up in the donor list and when assigning prizes.",
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Neu: Eigene Währung je Organisation',
      en: 'New: Your own currency per organization',
    },
    description: {
      de: 'Organisationen können jetzt in den Einstellungen ihre eigene Währung festlegen; Preise, Ziehungsergebnisse und Excel-Exporte zeigen diese Währung an.',
      en: 'Organizations can now set their own currency in settings; prices, draw results, and Excel exports display it.',
    },
  },
  {
    date: '2026-09-23',
    type: 'feature',
    title: {
      de: 'Neu: Verbesserte Darstellung auf dem Smartphone',
      en: 'New: Improved display on mobile phones',
    },
    description: {
      de: 'Login-Bildschirm, Kopfzeile, Tabellen und Formulare passen sich jetzt an schmale Bildschirme an, statt abgeschnitten zu werden.',
      en: 'The login screen, header, tables, and forms now adapt to narrow screens instead of getting cut off.',
    },
  },
  {
    date: '2026-09-15',
    type: 'feature',
    title: {
      de: 'Neu: Lose & QR-Codes in der Kundenverwaltung',
      en: 'New: Tickets & QR codes in customer management',
    },
    description: {
      de: 'Alle Lose eines Jahres – auch noch nicht vergebene – samt QR-Code ansehen, einzeln als PNG/SVG oder gesammelt als ZIP bzw. Druckerei-Excel herunterladen und leere Lose direkt generieren.',
      en: 'See every ticket of a year, including unassigned ones, with its QR code; download codes as PNG/SVG, all at once as ZIP or print-shop Excel, and generate blank tickets directly.',
    },
  },
  {
    date: '2026-09-13',
    type: 'feature',
    title: {
      de: 'Neu: Organisationen im Kundenportal wechseln',
      en: 'New: Switch between organizations in the customer portal',
    },
    description: {
      de: 'Kunden, die in mehreren Vereinen/Organisationen einen Gewinn eingelöst haben, können jetzt direkt zwischen ihnen wechseln, statt jedes Mal einen neuen QR-Code zu scannen.',
      en: "Customers who've claimed a prize in more than one organization can now switch between them directly, instead of scanning a fresh QR code each time.",
    },
  },
  {
    date: '2026-09-13',
    type: 'feature',
    title: {
      de: 'Neu: Kunden können ihr Konto oder ihre Daten selbst löschen',
      en: 'New: Customers can delete their account or their data themselves',
    },
    description: {
      de: 'Im Kundenportal können Kunden jetzt selbst ihr gesamtes Konto oder nur ihre Daten bei einer einzelnen Organisation löschen lassen.',
      en: 'In the customer portal, customers can now delete their whole account, or just their data at one organization, themselves.',
    },
  },
  {
    date: '2026-09-13',
    type: 'feature',
    title: {
      de: 'Neu: Kundenportal pro Organisation ein- oder ausschalten',
      en: 'New: Turn the customer portal on or off per organization',
    },
    description: {
      de: 'Super-Admins können jetzt für jede Organisation einzeln festlegen, ob das Kundenportal (die "PWA") erreichbar ist.',
      en: 'Super-Admins can now switch the customer portal (the "PWA") on or off individually for each organization.',
    },
  },
  {
    date: '2026-09-13',
    type: 'feature',
    title: {
      de: 'Neu: Eigene Daten herunterladen',
      en: 'New: Download your own data',
    },
    description: {
      de: 'Kunden können im Kundenportal jetzt eine Kopie der über sie gespeicherten Daten anfordern und herunterladen.',
      en: 'Customers can now request and download a copy of the data held about them, right in the customer portal.',
    },
  },
  {
    date: '2026-09-13',
    type: 'feature',
    title: {
      de: 'Neu: Impressum und Datenschutz immer sichtbar',
      en: 'New: Legal notice and privacy policy always visible',
    },
    description: {
      de: 'Impressum und Datenschutzerklärung sind jetzt über einen dauerhaften Link am Seitenende in beiden Anwendungen erreichbar.',
      en: 'The legal notice and privacy policy are now reachable via a persistent footer link in both apps.',
    },
  },
  {
    date: '2026-09-03',
    type: 'feature',
    title: {
      de: 'Neu: Was gibt’s Neues, direkt im Dashboard',
      en: "New: What's new, right on your dashboard",
    },
    description: {
      de: 'Ab sofort zeigt das Dashboard die letzten Neuerungen der Anwendung in verständlicher Sprache an.',
      en: "From now on, the dashboard shows the app's recent changes in plain language.",
    },
  },
]
