#!/bin/bash
# =====================================================
# Security Check Script für AdventskalenderTombola
# =====================================================
# Führt umfassende Sicherheitsprüfungen durch:
# - Flask CLI Configuration Check
# - Abhängigkeits-Scanning mit Safety
# - Code-Analyse mit Bandit
# =======================================================

set -e

# Farben
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🔒 AdventskalenderTombola Security Check${NC}"
echo "========================================"

ISSUES_FOUND=0

# 1. Flask CLI Security Check
echo -e "\n${BLUE}1. Flask CLI Security Check${NC}"
if command -v flask &> /dev/null; then
    echo "Running: flask security-check"
    if flask security-check; then
        echo -e "${GREEN}✓ Flask security check passed${NC}"
    else
        echo -e "${YELLOW}⚠ Flask security check found issues${NC}"
        ((ISSUES_FOUND++))
    fi
else
    echo -e "${YELLOW}⚠ Flask CLI not available${NC}"
fi

# 2. Safety Check für Dependencies
echo -e "\n${BLUE}2. Dependency Vulnerability Check${NC}"
if command -v safety &> /dev/null; then
    echo "Running: safety check"
    if safety check --full-report; then
        echo -e "${GREEN}✓ No known vulnerabilities found${NC}"
    else
        echo -e "${RED}✗ Vulnerabilities found in dependencies${NC}"
        ((ISSUES_FOUND++))
    fi
else
    echo -e "${YELLOW}⚠ Safety tool not installed. Install with: pip install safety${NC}"
    ((ISSUES_FOUND++))
fi

# 3. Bandit Code Security Analysis
echo -e "\n${BLUE}3. Code Security Analysis${NC}"
if command -v bandit &> /dev/null; then
    echo "Running: bandit -r app/"
    if bandit -r app/ -f txt | grep -q "No issues identified"; then
        echo -e "${GREEN}✓ No code security issues found${NC}"
    else
        echo -e "${YELLOW}⚠ Code security issues found${NC}"
        bandit -r app/ -f txt
        ((ISSUES_FOUND++))
    fi
else
    echo -e "${YELLOW}⚠ Bandit tool not installed. Install with: pip install bandit${NC}"
    ((ISSUES_FOUND++))
fi

# 4. Environment Variables Check
echo -e "\n${BLUE}4. Environment Variables Check${NC}"
REQUIRED_VARS=("JWT_SECRET_KEY" "ADMIN_PASSWORD")
for var in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        echo -e "${RED}✗ $var not set${NC}"
        ((ISSUES_FOUND++))
    else
        echo -e "${GREEN}✓ $var is set${NC}"
    fi
done

# Summary
echo -e "\n${BLUE}=======================================${NC}"
if [ $ISSUES_FOUND -eq 0 ]; then
    echo -e "${GREEN}🎉 All security checks passed!${NC}"
    exit 0
else
    echo -e "${RED}⚠ $ISSUES_FOUND security issue(s) found${NC}"
    echo -e "${YELLOW}Please address the issues above before deploying.${NC}"
    exit 1
fi