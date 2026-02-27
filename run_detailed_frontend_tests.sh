#!/bin/bash
# Shell script to run frontend tests with full detailed output

cd "$(dirname "$0")/sair-dashboard" || exit

echo "================================================="
echo "   SAIR FRONTEND TESTS (DETAILED EXECUTION)      "
echo "================================================="
echo "Framework: Vitest + React Testing Library"
echo "Executing all test cases showing full name, hierarchy, and console logs."
echo ""

# Run Vitest with --reporter=verbose so we see every single test name run
# and --silent=false so we don't suppress console.log if there are any
npx vitest run --reporter=verbose --silent=false

echo ""
echo "================================================="
echo "              FRONTEND TESTS COMPLETE            "
echo "================================================="
