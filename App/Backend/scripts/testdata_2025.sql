-- ============================================================================
-- Testdaten für Adventskalender-Tombola 2025
-- ============================================================================
-- 
-- Dieses Script erstellt einen kompletten Testdatensatz für das Jahr 2025:
-- - 1 Jahr-Kontext (2025)
-- - 1 Year Metadata (Konfiguration)
-- - 10 Spender (Donatoren)
-- - 30 Kunden mit jeweils 2-5 Gewinnnummern (insgesamt ~100 Nummern)
-- - 50 Items (Preise) mit verschiedenen Werten und Date-Ranges
-- - 3 Blocks für zusammengehörige Preise
--
-- Verwendung:
--   PostgreSQL: psql -U username -d dbname -f testdata_2025.sql
--   SQLite:     sqlite3 database.db < testdata_2025.sql
--
-- ACHTUNG: Script löscht bestehende Daten für 2025!
-- ============================================================================

BEGIN;

-- ============================================================================
-- 1. CLEANUP: Lösche bestehende Daten für 2025 (Reihenfolge wegen Foreign Keys!)
-- ============================================================================

-- Delete in reverse dependency order
DELETE FROM draw_assignments WHERE draw_result_id IN (SELECT id FROM draw_result WHERE year = 2025);
DELETE FROM draw_result WHERE year = 2025;
DELETE FROM item_block_assignments WHERE item_id IN (SELECT id FROM items WHERE year = 2025);
DELETE FROM winning_numbers WHERE year = 2025;
DELETE FROM items WHERE year = 2025;
DELETE FROM blocks; -- Blocks haben kein year, daher alle löschen
DELETE FROM customers WHERE id IN (SELECT customer_id FROM winning_numbers WHERE year = 2025);
DELETE FROM year_metadata WHERE year = 2025;
DELETE FROM year_context WHERE current_year = 2025;

-- Donatoren NICHT löschen (werden wiederverwendet oder neu erstellt)

-- ============================================================================
-- 2. YEAR CONTEXT & METADATA
-- ============================================================================

-- Jahr 2025 anlegen
INSERT INTO year_context (current_year, created_at, updated_at)
VALUES (2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- Year Metadata mit Konfiguration
INSERT INTO year_metadata (year, highest_ticket_number, max_double_winners, max_triple_winners, created_at, updated_at)
VALUES (
    2025,  -- Jahr (Integer, kein Foreign Key!)
    200,   -- Höchste Gewinnnummer
    10,    -- Max. 10 Zweifachgewinner
    5,     -- Max. 5 Dreifachgewinner
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
);

-- ============================================================================
-- 3. SPENDER / DONATOREN
-- ============================================================================

INSERT INTO donators (name, street, house_number, city, postal_code, phone, email, created_at, updated_at)
VALUES 
    ('Metzgerei Schmidt', 'Hauptstraße', '15', 'München', '80331', '089/12345678', 'schmidt@metzgerei.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Bäckerei Müller', 'Bahnhofstraße', '42', 'München', '80335', '089/23456789', 'info@baeckerei-mustermann.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Elektro Wagner', 'Industriestraße', '8', 'München', '80339', '089/34567890', 'kontakt@elektro-wagner.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Blumen Huber', 'Marktplatz', '3', 'München', '80331', '089/45678901', 'huber@blumen.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Buchhandlung Scholz', 'Leopoldstraße', '125', 'München', '80802', '089/56789012', 'info@scholz-buch.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Weingut Hofmann', 'Weinbergstraße', '17', 'Würzburg', '97070', '0931/67890123', 'hofmann@weingut.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Sport Fischer', 'Sportplatzweg', '22', 'München', '80809', '089/78901234', 'fischer@sport.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Kosmetik Weber', 'Kaufingerstraße', '7', 'München', '80331', '089/89012345', 'weber@kosmetik.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Restaurant Adler', 'Theresienstraße', '56', 'München', '80333', '089/90123456', 'adler@restaurant.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Reisebüro Sommer', 'Karlsplatz', '12', 'München', '80335', '089/01234567', 'sommer@reisen.example', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- ============================================================================
-- 4. KUNDEN mit GEWINNNUMMERN
-- ============================================================================

-- 30 Kunden anlegen
INSERT INTO customers (first_name, last_name, street, house_number, city, postal_code, email, phone, created_at, updated_at)
VALUES 
    ('Max', 'Mustermann', 'Musterstraße', '1', 'München', '80331', 'max.mustermann@example.test', '0171/1234567', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Maria', 'Meier', 'Kirchenweg', '5', 'München', '80335', 'maria.meier@example.test', '0172/2345678', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Thomas', 'Schmidt', 'Gartenstraße', '12', 'München', '80339', 'thomas.schmidt@example.test', '0173/3456789', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Anna', 'Wagner', 'Bergweg', '8', 'München', '80802', 'anna.wagner@example.test', '0174/4567890', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Michael', 'Becker', 'Seestraße', '23', 'München', '80809', 'michael.becker@example.test', '0175/5678901', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Julia', 'Koch', 'Waldweg', '17', 'München', '80331', 'julia.koch@example.test', '0176/6789012', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Peter', 'Hoffmann', 'Dorfstraße', '42', 'München', '80333', 'peter.hoffmann@example.test', '0177/7890123', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Sarah', 'Schulz', 'Lindenallee', '9', 'München', '80335', 'sarah.schulz@example.test', '0178/8901234', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Christian', 'Richter', 'Rosenweg', '15', 'München', '80339', 'christian.richter@example.test', '0179/9012345', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Laura', 'Klein', 'Ahornstraße', '7', 'München', '80802', 'laura.klein@example.test', '0170/0123456', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Daniel', 'Wolf', 'Eichenweg', '28', 'München', '80809', 'daniel.wolf@example.test', '0171/1111111', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Lisa', 'Schröder', 'Buchenallee', '33', 'München', '80331', 'lisa.schroeder@example.test', '0172/2222222', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Stefan', 'Neumann', 'Birkenweg', '11', 'München', '80333', 'stefan.neumann@example.test', '0173/3333333', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Sandra', 'Braun', 'Kastanienstraße', '44', 'München', '80335', 'sandra.braun@example.test', '0174/4444444', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Markus', 'Jung', 'Fichtenweg', '6', 'München', '80339', 'markus.jung@example.test', '0175/5555555', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Nicole', 'Hartmann', 'Tannenstraße', '19', 'München', '80802', 'nicole.hartmann@example.test', '0176/6666666', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Andreas', 'Zimmermann', 'Ulmenweg', '25', 'München', '80809', 'andreas.zimmermann@example.test', '0177/7777777', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Sabine', 'Krüger', 'Pappelallee', '3', 'München', '80331', 'sabine.krueger@example.test', '0178/8888888', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Robert', 'Schmitt', 'Weidenweg', '14', 'München', '80333', 'robert.schmitt@example.test', '0179/9999999', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Petra', 'Werner', 'Eschenstraße', '21', 'München', '80335', 'petra.werner@example.test', '0170/1010101', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Frank', 'Schwarz', 'Ahornweg', '37', 'München', '80339', 'frank.schwarz@example.test', '0171/2020202', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Monika', 'Zimmermann', 'Lärchenstraße', '9', 'München', '80802', 'monika.zimmermann2@example.test', '0172/3030303', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Jürgen', 'Krause', 'Zypressenweg', '16', 'München', '80809', 'juergen.krause@example.test', '0173/4040404', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Angelika', 'Lange', 'Kiefernallee', '29', 'München', '80331', 'angelika.lange@example.test', '0174/5050505', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Wolfgang', 'Kraus', 'Erlensteg', '4', 'München', '80333', 'wolfgang.kraus@example.test', '0175/6060606', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Claudia', 'Köhler', 'Lindenstraße', '31', 'München', '80335', 'claudia.koehler@example.test', '0176/7070707', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Ralf', 'Herrmann', 'Rosenallee', '18', 'München', '80339', 'ralf.herrmann@example.test', '0177/8080808', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Ute', 'König', 'Tulpenweg', '22', 'München', '80802', 'ute.koenig@example.test', '0178/9090909', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Bernd', 'Kaiser', 'Nelkenstraße', '13', 'München', '80809', 'bernd.kaiser@example.test', '0179/1212121', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    ('Karin', 'Schulte', 'Veilchenweg', '27', 'München', '80331', 'karin.schulte@example.test', '0170/3131313', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- Gewinnnummern verteilen (2-5 pro Kunde, insgesamt ~100 Nummern)
-- Customer 1: Nummern 1-3
INSERT INTO winning_numbers (number, customer_id, year, created_at, updated_at)
SELECT 1, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'max.mustermann@example.test'
UNION ALL SELECT 2, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'max.mustermann@example.test'
UNION ALL SELECT 3, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'max.mustermann@example.test'
-- Customer 2: Nummern 4-7
UNION ALL SELECT 4, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'maria.meier@example.test'
UNION ALL SELECT 5, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'maria.meier@example.test'
UNION ALL SELECT 6, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'maria.meier@example.test'
UNION ALL SELECT 7, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'maria.meier@example.test'
-- Customer 3: Nummern 8-10
UNION ALL SELECT 8, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'thomas.schmidt@example.test'
UNION ALL SELECT 9, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'thomas.schmidt@example.test'
UNION ALL SELECT 10, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'thomas.schmidt@example.test'
-- Customer 4: Nummern 11-15
UNION ALL SELECT 11, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'anna.wagner@example.test'
UNION ALL SELECT 12, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'anna.wagner@example.test'
UNION ALL SELECT 13, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'anna.wagner@example.test'
UNION ALL SELECT 14, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'anna.wagner@example.test'
UNION ALL SELECT 15, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'anna.wagner@example.test'
-- Customer 5: Nummern 16-18
UNION ALL SELECT 16, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'michael.becker@example.test'
UNION ALL SELECT 17, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'michael.becker@example.test'
UNION ALL SELECT 18, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'michael.becker@example.test'
-- Weitere Kunden: Nummern 19-100
UNION ALL SELECT 19, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'julia.koch@example.test'
UNION ALL SELECT 20, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'julia.koch@example.test'
UNION ALL SELECT 21, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'peter.hoffmann@example.test'
UNION ALL SELECT 22, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'peter.hoffmann@example.test'
UNION ALL SELECT 23, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'peter.hoffmann@example.test'
UNION ALL SELECT 24, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sarah.schulz@example.test'
UNION ALL SELECT 25, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sarah.schulz@example.test'
UNION ALL SELECT 26, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'christian.richter@example.test'
UNION ALL SELECT 27, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'christian.richter@example.test'
UNION ALL SELECT 28, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'christian.richter@example.test'
UNION ALL SELECT 29, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'christian.richter@example.test'
UNION ALL SELECT 30, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'laura.klein@example.test'
UNION ALL SELECT 31, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'laura.klein@example.test'
UNION ALL SELECT 32, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'daniel.wolf@example.test'
UNION ALL SELECT 33, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'daniel.wolf@example.test'
UNION ALL SELECT 34, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'daniel.wolf@example.test'
UNION ALL SELECT 35, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'lisa.schroeder@example.test'
UNION ALL SELECT 36, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'lisa.schroeder@example.test'
UNION ALL SELECT 37, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'stefan.neumann@example.test'
UNION ALL SELECT 38, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'stefan.neumann@example.test'
UNION ALL SELECT 39, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'stefan.neumann@example.test'
UNION ALL SELECT 40, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'stefan.neumann@example.test'
UNION ALL SELECT 41, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sandra.braun@example.test'
UNION ALL SELECT 42, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sandra.braun@example.test'
UNION ALL SELECT 43, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'markus.jung@example.test'
UNION ALL SELECT 44, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'markus.jung@example.test'
UNION ALL SELECT 45, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'markus.jung@example.test'
UNION ALL SELECT 46, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'nicole.hartmann@example.test'
UNION ALL SELECT 47, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'nicole.hartmann@example.test'
UNION ALL SELECT 48, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'andreas.zimmermann@example.test'
UNION ALL SELECT 49, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'andreas.zimmermann@example.test'
UNION ALL SELECT 50, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'andreas.zimmermann@example.test'
UNION ALL SELECT 51, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sabine.krueger@example.test'
UNION ALL SELECT 52, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sabine.krueger@example.test'
UNION ALL SELECT 53, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'robert.schmitt@example.test'
UNION ALL SELECT 54, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'robert.schmitt@example.test'
UNION ALL SELECT 55, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'robert.schmitt@example.test'
UNION ALL SELECT 56, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'petra.werner@example.test'
UNION ALL SELECT 57, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'petra.werner@example.test'
UNION ALL SELECT 58, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'frank.schwarz@example.test'
UNION ALL SELECT 59, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'frank.schwarz@example.test'
UNION ALL SELECT 60, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'frank.schwarz@example.test'
UNION ALL SELECT 61, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'frank.schwarz@example.test'
UNION ALL SELECT 62, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'monika.zimmermann2@example.test'
UNION ALL SELECT 63, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'monika.zimmermann2@example.test'
UNION ALL SELECT 64, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'juergen.krause@example.test'
UNION ALL SELECT 65, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'juergen.krause@example.test'
UNION ALL SELECT 66, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'juergen.krause@example.test'
UNION ALL SELECT 67, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'angelika.lange@example.test'
UNION ALL SELECT 68, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'angelika.lange@example.test'
UNION ALL SELECT 69, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'wolfgang.kraus@example.test'
UNION ALL SELECT 70, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'wolfgang.kraus@example.test'
UNION ALL SELECT 71, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'wolfgang.kraus@example.test'
UNION ALL SELECT 72, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'claudia.koehler@example.test'
UNION ALL SELECT 73, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'claudia.koehler@example.test'
UNION ALL SELECT 74, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'ralf.herrmann@example.test'
UNION ALL SELECT 75, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'ralf.herrmann@example.test'
UNION ALL SELECT 76, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'ralf.herrmann@example.test'
UNION ALL SELECT 77, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'ralf.herrmann@example.test'
UNION ALL SELECT 78, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'ute.koenig@example.test'
UNION ALL SELECT 79, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'ute.koenig@example.test'
UNION ALL SELECT 80, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'bernd.kaiser@example.test'
UNION ALL SELECT 81, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'bernd.kaiser@example.test'
UNION ALL SELECT 82, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'bernd.kaiser@example.test'
UNION ALL SELECT 83, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'karin.schulte@example.test'
UNION ALL SELECT 84, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'karin.schulte@example.test'
UNION ALL SELECT 85, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'karin.schulte@example.test'
-- Weitere Nummern für bessere Verteilung
UNION ALL SELECT 86, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'max.mustermann@example.test'
UNION ALL SELECT 87, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'maria.meier@example.test'
UNION ALL SELECT 88, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'thomas.schmidt@example.test'
UNION ALL SELECT 89, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'anna.wagner@example.test'
UNION ALL SELECT 90, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'michael.becker@example.test'
UNION ALL SELECT 91, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'julia.koch@example.test'
UNION ALL SELECT 92, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'peter.hoffmann@example.test'
UNION ALL SELECT 93, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sarah.schulz@example.test'
UNION ALL SELECT 94, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'christian.richter@example.test'
UNION ALL SELECT 95, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'laura.klein@example.test'
UNION ALL SELECT 96, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'daniel.wolf@example.test'
UNION ALL SELECT 97, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'lisa.schroeder@example.test'
UNION ALL SELECT 98, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'stefan.neumann@example.test'
UNION ALL SELECT 99, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'sandra.braun@example.test'
UNION ALL SELECT 100, id, 2025, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM customers WHERE email = 'markus.jung@example.test';

-- ============================================================================
-- 5. ITEMS (PREISE)
-- ============================================================================

-- 50 Items mit verschiedenen Werten, Date-Ranges und Quantitäten
INSERT INTO items (name, notes, unit_price, quantity, year, raffle_start_day, raffle_end_day, donator_id, created_at, updated_at)
SELECT 
    'Gutschein Metzgerei 50€', 
    'Gutschein für frisches Fleisch und Wurst', 
    50.00, 1, 2025, 1, 24, 
    id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP 
FROM donators WHERE name = 'Metzgerei Schmidt'
UNION ALL SELECT 'Brot-Korb Premium', 'Große Auswahl an frischem Brot', 30.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Bäckerei Müller'
UNION ALL SELECT 'Kaffeemaschine', 'Vollautomatische Kaffeemaschine', 250.00, 1, 2025, 10, 20, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Elektro Wagner'
UNION ALL SELECT 'Blumenstrauß Deluxe', 'Großer Blumenstrauß der Saison', 45.00, 3, 2025, 1, 15, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Blumen Huber'
UNION ALL SELECT 'Buchgutschein 30€', 'Gutschein für Bücher nach Wahl', 30.00, 5, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Buchhandlung Scholz'
UNION ALL SELECT 'Weinpaket Klassik', '6 Flaschen ausgewählter Rotwein', 80.00, 2, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Weingut Hofmann'
UNION ALL SELECT 'Fitness-Set', 'Yoga-Matte, Hanteln, Widerstandsband', 60.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Sport Fischer'
UNION ALL SELECT 'Kosmetik-Paket Winter', 'Pflegeset für die kalte Jahreszeit', 40.00, 4, 2025, 1, 12, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Kosmetik Weber'
UNION ALL SELECT 'Restaurant-Gutschein 2 Personen', 'Dinner für 2 Personen', 100.00, 1, 2025, 12, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Restaurant Adler'
UNION ALL SELECT 'Kurzurlaub-Gutschein', 'Wochenende in den Bergen', 200.00, 1, 2025, 18, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Reisebüro Sommer'
-- Weitere Items
UNION ALL SELECT 'Lebkuchen-Set', 'Traditionelle Nürnberger Lebkuchen', 25.00, 3, 2025, 1, 10, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Bäckerei Müller'
UNION ALL SELECT 'LED-Lichterkette', '10m Lichterkette für Außen', 35.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Elektro Wagner'
UNION ALL SELECT 'Adventskranz Premium', 'Handgemachter Adventskranz', 40.00, 4, 2025, 1, 5, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Blumen Huber'
UNION ALL SELECT 'Kochbuch-Paket', '3 Kochbücher verschiedener Küchen', 50.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Buchhandlung Scholz'
UNION ALL SELECT 'Glühwein-Set', '12 Flaschen Premium Glühwein', 60.00, 1, 2025, 1, 15, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Weingut Hofmann'
UNION ALL SELECT 'Skipass Wochenende', '2-Tages-Pass für Skigebiet', 90.00, 1, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Sport Fischer'
UNION ALL SELECT 'Wellness-Gutschein', 'Massage und Sauna für 1 Person', 75.00, 2, 2025, 10, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Kosmetik Weber'
UNION ALL SELECT 'Brunch für 2', 'Sonntagsbrunch im Restaurant', 50.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Restaurant Adler'
UNION ALL SELECT 'Städtereise-Gutschein', 'Wochenende in deutscher Großstadt', 150.00, 1, 2025, 10, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Reisebüro Sommer'
UNION ALL SELECT 'Bratwurst-Paket', '2kg gemischte Bratwürste', 20.00, 3, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Metzgerei Schmidt'
UNION ALL SELECT 'Stollen klassisch', 'Original Dresdner Christstollen', 18.00, 5, 2025, 1, 20, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Bäckerei Müller'
UNION ALL SELECT 'Smart Home Starter', 'Intelligente Steckdose mit Timer', 45.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Elektro Wagner'
UNION ALL SELECT 'Orchidee im Topf', 'Prächtige Orchidee mit Übertopf', 30.00, 3, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Blumen Huber'
UNION ALL SELECT 'Hörbuch-Abo 3 Monate', 'Zugang zu Hörbuch-Plattform', 25.00, 3, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Buchhandlung Scholz'
UNION ALL SELECT 'Champagner Flasche', 'Premium Champagner 0,75l', 55.00, 2, 2025, 20, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Weingut Hofmann'
UNION ALL SELECT 'Laufschuhe', 'Professionelle Laufschuhe Gr. 42', 110.00, 1, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Sport Fischer'
UNION ALL SELECT 'Parfum-Set', 'Edle Duft-Kollektion', 85.00, 1, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Kosmetik Weber'
UNION ALL SELECT 'Menü für 4 Personen', 'Festliches 4-Gang-Menü', 180.00, 1, 2025, 20, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Restaurant Adler'
UNION ALL SELECT 'Thermenbesuch 2 Personen', 'Tageskarte Therme', 70.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Reisebüro Sommer'
UNION ALL SELECT 'Grill-Paket XXL', '5kg Grillgut gemischt', 75.00, 1, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Metzgerei Schmidt'
UNION ALL SELECT 'Plätzchen-Mix', '1kg gemischte Weihnachtsplätzchen', 22.00, 4, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Bäckerei Müller'
UNION ALL SELECT 'Bluetooth-Lautsprecher', 'Tragbarer Lautsprecher wasserdicht', 65.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Elektro Wagner'
UNION ALL SELECT 'Zimmerpflanzen-Set', '3 pflegeleichte Zimmerpflanzen', 35.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Blumen Huber'
UNION ALL SELECT 'Bestseller Buch-Trio', '3 aktuelle Bestseller', 45.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Buchhandlung Scholz'
UNION ALL SELECT 'Weinprobe für 2', 'Weinverkostung mit Sommelier', 65.00, 1, 2025, 10, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Weingut Hofmann'
UNION ALL SELECT 'Sporttasche Premium', 'Hochwertige Sporttasche 40L', 55.00, 1, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Sport Fischer'
UNION ALL SELECT 'Gesichtspflege-Set', 'Anti-Aging Pflegeserie', 90.00, 1, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Kosmetik Weber'
UNION ALL SELECT 'Kochkurs für 2', 'Italienischer Kochkurs', 120.00, 1, 2025, 5, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Restaurant Adler'
UNION ALL SELECT 'Musical-Tickets 2 Personen', 'Eintrittskarten Musical München', 140.00, 1, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Reisebüro Sommer'
UNION ALL SELECT 'Rinderbraten Premium', '2kg Rinderbraten', 45.00, 2, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Metzgerei Schmidt'
UNION ALL SELECT 'Frühstücks-Korb', 'Großer Frühstückskorb mit Gebäck', 35.00, 3, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Bäckerei Müller'
UNION ALL SELECT 'Staubsauger-Roboter', 'Automatischer Saugroboter', 180.00, 1, 2025, 10, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Elektro Wagner'
UNION ALL SELECT 'Rosenstrauß XXL', '24 rote Rosen', 60.00, 2, 2025, 18, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Blumen Huber'
UNION ALL SELECT 'Kalender 2026 Set', '3 Wandkalender verschiedene Motive', 28.00, 2, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Buchhandlung Scholz'
UNION ALL SELECT 'Sekt-Paket Party', '12 Flaschen Sekt', 70.00, 1, 2025, 20, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Weingut Hofmann'
UNION ALL SELECT 'Fahrradhelm Premium', 'Sicherheitshelm mit LED', 75.00, 1, 2025, 1, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Sport Fischer'
UNION ALL SELECT 'Make-Up Set Deluxe', 'Professionelles Make-Up Set', 95.00, 1, 2025, 10, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Kosmetik Weber'
UNION ALL SELECT 'Cocktail-Abend für 4', 'Cocktail-Workshop mit Verkostung', 110.00, 1, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Restaurant Adler'
UNION ALL SELECT 'Ballonfahrt für 2', 'Heißluftballon-Fahrt', 280.00, 1, 2025, 15, 24, id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP FROM donators WHERE name = 'Reisebüro Sommer';

-- ============================================================================
-- 6. BLOCKS (zusammengehörige Preise)
-- ============================================================================

-- Block 1: Wellness-Paket (Massage + Kosmetik)
INSERT INTO blocks (name, description, created_at, updated_at)
VALUES ('Wellness-Paket Komplett', 'Massage und Gesichtsbehandlung', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- Block 2: Gourmet-Paket (Restaurant + Wein)
INSERT INTO blocks (name, description, created_at, updated_at)
VALUES ('Gourmet-Abend für 2', 'Restaurant-Gutschein mit Wein-Paket', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- Block 3: Sport-Paket (Fitness + Laufschuhe)
INSERT INTO blocks (name, description, created_at, updated_at)
VALUES ('Sport & Fitness Komplett', 'Alles für den sportlichen Start', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- Block-Zuordnungen erstellen
INSERT INTO item_block_assignments (item_id, block_id, quantity, created_at, updated_at)
SELECT i.id, b.id, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM items i, blocks b
WHERE i.name = 'Wellness-Gutschein' AND b.name = 'Wellness-Paket Komplett'
UNION ALL
SELECT i.id, b.id, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM items i, blocks b
WHERE i.name = 'Gesichtspflege-Set' AND b.name = 'Wellness-Paket Komplett'
UNION ALL
SELECT i.id, b.id, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM items i, blocks b
WHERE i.name = 'Restaurant-Gutschein 2 Personen' AND b.name = 'Gourmet-Abend für 2'
UNION ALL
SELECT i.id, b.id, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM items i, blocks b
WHERE i.name = 'Weinpaket Klassik' AND b.name = 'Gourmet-Abend für 2'
UNION ALL
SELECT i.id, b.id, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM items i, blocks b
WHERE i.name = 'Fitness-Set' AND b.name = 'Sport & Fitness Komplett'
UNION ALL
SELECT i.id, b.id, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM items i, blocks b
WHERE i.name = 'Laufschuhe' AND b.name = 'Sport & Fitness Komplett';

COMMIT;

-- ============================================================================
-- Zusammenfassung
-- ============================================================================

SELECT 
    'Jahr 2025' as entity,
    (SELECT COUNT(*) FROM year_context WHERE current_year = 2025) as count
UNION ALL SELECT 'Spender', (SELECT COUNT(*) FROM donators)
UNION ALL SELECT 'Kunden', (SELECT COUNT(*) FROM customers)
UNION ALL SELECT 'Gewinnnummern', (SELECT COUNT(*) FROM winning_numbers WHERE year = 2025)
UNION ALL SELECT 'Items (Preise)', (SELECT COUNT(*) FROM items WHERE year = 2025)
UNION ALL SELECT 'Blocks', (SELECT COUNT(*) FROM blocks)
UNION ALL SELECT 'Block-Zuordnungen', (SELECT COUNT(*) FROM item_block_assignments);

-- ============================================================================
-- FERTIG! Testdaten für 2025 erfolgreich erstellt.
-- 
-- Nächste Schritte:
-- 1. Backend starten: flask run
-- 2. Auslosung durchführen: POST /api/draws/2025
-- 3. Ergebnisse prüfen: GET /api/draws/2025/latest
-- ============================================================================
