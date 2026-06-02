#!/bin/bash
set -e

cd "$(dirname "$0")"

echo ""
echo "  ✈  RouteIQ — Airline Route Intelligence"
echo "  ─────────────────────────────────────────"

# Check dependencies
python3 -c "import anthropic, flask" 2>/dev/null || {
  echo "  Installing dependencies..."
  pip3 install anthropic flask --quiet
}

echo "  Starting server on http://localhost:5001"
echo "  Open your browser to: http://localhost:5001"
echo ""

python3 server.py
