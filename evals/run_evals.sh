#!/usr/bin/env bash
# Run the AstroAgent evaluation suite.
# Usage: bash evals/run_evals.sh [--no-spotcheck]
# Set BACKEND_URL env var to override the default http://localhost:8000.

set -euo pipefail
cd "$(dirname "$0")"

echo "Installing eval dependencies..."
pip install -r requirements.txt -q

echo ""
python evaluator.py "$@"
