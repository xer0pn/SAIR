#!/bin/bash
# Shell script to run backend tests with full detailed output

cd "$(dirname "$0")" || exit

echo "================================================="
echo "   SAIR BACKEND TESTS (DETAILED EXECUTION)       "
echo "================================================="
echo "Framework: Pytest"
echo "Executing all 93 test cases highlighting individual names and showing process output."
echo ""

# Activate virtual environment if present
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Run pytest with -v (verbose) and -s (show print/stdout outputs during test execution)
python3 -m pytest tests/unit_test/ -v -s

echo ""
echo "================================================="
echo "               BACKEND TESTS COMPLETE            "
echo "================================================="
