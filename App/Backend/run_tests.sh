#!/bin/bash
# =====================================================
# Backend Test Runner für Unix/Linux/MacOS
# =====================================================
# Dieses Script führt alle Backend-Tests aus und generiert
# Coverage-Reports. Kann sowohl lokal als auch in CI/CD verwendet werden.
#
# Verwendung:
#   ./run_tests.sh                    # Alle Tests
#   ./run_tests.sh --quick            # Nur Tests, kein Coverage
#   ./run_tests.sh --coverage         # Mit Coverage-Report
#   ./run_tests.sh --verbose          # Verbose Output
#   ./run_tests.sh --test test_auth.py  # Einzelne Test-Datei
# =====================================================

set -e  # Exit on error

# Cleanup handler: deactivate venv on exit
cleanup() {
    if [ -n "$VIRTUAL_ENV" ]; then
        deactivate 2>/dev/null || true
    fi
}
trap cleanup EXIT

# Farben für Output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Parse Arguments
QUICK=false
COVERAGE=false
VERBOSE=false
TEST_FILE=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --quick)
            QUICK=true
            shift
            ;;
        --coverage)
            COVERAGE=true
            shift
            ;;
        --verbose)
            VERBOSE=true
            shift
            ;;
        --test)
            TEST_FILE="$2"
            shift 2
            ;;
        *)
            echo -e "${RED}Unbekannte Option: $1${NC}"
            exit 1
            ;;
    esac
done

echo -e "${CYAN}================================================${NC}"
echo -e "${CYAN}  Backend Test Runner - AdventskalenderTombola${NC}"
echo -e "${CYAN}================================================${NC}"
echo ""

# Prüfe ob wir im richtigen Verzeichnis sind
if [ ! -f "app.py" ]; then
    echo -e "${RED}❌ Fehler: Bitte führe dieses Script im Backend-Verzeichnis aus!${NC}"
    echo -e "${RED}   cd App/Backend${NC}"
    exit 1
fi

# Prüfe ob Virtual Environment existiert
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}⚠️  Virtual Environment nicht gefunden!${NC}"
    echo -e "${CYAN}   Erstelle Virtual Environment...${NC}"
    python3 -m venv venv
fi

# Aktiviere Virtual Environment
echo -e "${CYAN}🔧 Aktiviere Virtual Environment...${NC}"
source venv/bin/activate

# Prüfe ob pytest installiert ist
echo -e "${CYAN}📦 Prüfe Dependencies...${NC}"
if ! python -c "import pytest" 2>/dev/null; then
    echo -e "${YELLOW}⚠️  pytest nicht gefunden. Installiere Dependencies...${NC}"
    pip install -r requirements-dev.txt
fi

# Setze PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Setze Test-Environment-Variablen
export FLASK_ENV=testing
export SECRET_KEY=test-secret-key-for-local-testing
export JWT_SECRET_KEY=test-jwt-secret-key-for-local-testing
export DATABASE_URL=sqlite:///:memory:

echo -e "${CYAN}🗄️  Initialisiere Test-Datenbank...${NC}"
# Für Tests verwenden wir in-memory DB, daher keine Migration nötig

# Baue pytest Command
PYTEST_CMD="pytest"

# Test-Datei oder Verzeichnis
if [ -n "$TEST_FILE" ]; then
    PYTEST_CMD="$PYTEST_CMD $TEST_FILE"
else
    PYTEST_CMD="$PYTEST_CMD app/"
fi

# Verbose Mode
if [ "$VERBOSE" = true ]; then
    PYTEST_CMD="$PYTEST_CMD -v -s"
else
    PYTEST_CMD="$PYTEST_CMD -v"
fi

# Coverage oder Quick Mode
if [ "$COVERAGE" = true ] || [ "$QUICK" = false ]; then
    echo -e "${CYAN}📊 Führe Tests mit Coverage aus...${NC}"
    PYTEST_CMD="$PYTEST_CMD --cov=app --cov-report=term --cov-report=xml --cov-report=html"
else
    echo -e "${CYAN}🚀 Führe Tests im Quick Mode aus (ohne Coverage)...${NC}"
fi

echo ""
echo -e "${CYAN}Kommando: $PYTEST_CMD${NC}"
echo ""
echo -e "${CYAN}🧪 Starte Tests...${NC}"
echo ""

# Führe Tests aus
$PYTEST_CMD

TEST_EXIT_CODE=$?

echo ""
echo -e "${CYAN}================================================${NC}"

if [ $TEST_EXIT_CODE -eq 0 ]; then
    echo -e "${GREEN}✅ Alle Tests erfolgreich!${NC}"
    
    if [ "$COVERAGE" = true ] || [ "$QUICK" = false ]; then
        echo ""
        echo -e "${CYAN}📊 Coverage-Reports generiert:${NC}"
        echo -e "${CYAN}   - Terminal: siehe oben${NC}"
        echo -e "${CYAN}   - XML: coverage.xml${NC}"
        echo -e "${CYAN}   - HTML: htmlcov/index.html${NC}"
        echo ""
        echo -e "${CYAN}💡 HTML-Report öffnen:${NC}"
        echo -e "${CYAN}   open htmlcov/index.html (MacOS)${NC}"
        echo -e "${CYAN}   xdg-open htmlcov/index.html (Linux)${NC}"
    fi
else
    echo -e "${RED}❌ Tests fehlgeschlagen!${NC}"
    echo ""
    echo -e "${CYAN}💡 Tipps:${NC}"
    echo -e "${CYAN}   - Prüfe die Fehlermeldungen oben${NC}"
    echo -e "${CYAN}   - Führe einzelne Tests aus: ./run_tests.sh --test test_auth.py${NC}"
    echo -e "${CYAN}   - Verbose Mode: ./run_tests.sh --verbose${NC}"
fi

echo -e "${CYAN}================================================${NC}"
echo ""

exit $TEST_EXIT_CODE
