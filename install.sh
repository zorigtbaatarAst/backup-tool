#!/bin/bash
# install.sh — Mac/Linux нэг командаар суулгах
set -e

GREEN='\033[92m'; YELLOW='\033[93m'; RED='\033[91m'; BOLD='\033[1m'; NC='\033[0m'
ok()   { echo -e "${GREEN}  ✓ $1${NC}"; }
warn() { echo -e "${YELLOW}  ⚠ $1${NC}"; }
err()  { echo -e "${RED}  ✗ $1${NC}"; }
info() { echo -e "  → $1"; }

echo ""
echo -e "${BOLD}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}║     MongoDB Backup Manager — Install             ║${NC}"
echo -e "${BOLD}╚══════════════════════════════════════════════════╝${NC}"
echo ""

# Python шалгах
PYTHON=""
for py in python3.12 python3.11 python3.10 python3.9 python3 python; do
    if command -v $py &>/dev/null; then
        VER=$($py --version 2>&1 | awk '{print $2}')
        MAJOR=$(echo $VER | cut -d. -f1)
        MINOR=$(echo $VER | cut -d. -f2)
        if [ "$MAJOR" -ge 3 ] && [ "$MINOR" -ge 9 ] 2>/dev/null; then
            PYTHON=$py
            ok "Python $VER олдлоо ($py)"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    err "Python 3.9+ олдсонгүй"
    OS=$(uname -s)
    if [ "$OS" = "Darwin" ]; then
        info "Суулгах: brew install python3"
    else
        info "Суулгах: sudo apt install python3  эсвэл  sudo dnf install python3"
    fi
    exit 1
fi

# Script байгаа директор руу явах
cd "$(dirname "$0")"
info "Working dir: $(pwd)"

# Setup ажиллуулах
$PYTHON setup.py

echo ""
echo -e "${GREEN}${BOLD}  Суулгалт дууслаа!${NC}"
echo ""
echo "  Одоо ажиллуулах:"
echo -e "  ${BOLD}  ./start-ui.sh${NC}   — Web UI нээх"
echo ""
