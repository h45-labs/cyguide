#!/usr/bin/env bash
# CyGuide Release Preflight Check
# Verifies codebase health, wheel build, and bundled asset integrity before release.
set -euo pipefail

echo "========================================================"
echo "         CyGuide Release Preflight Sanity Check         "
echo "========================================================"

PYTHON_BIN="python3"
if [ -f ".venv/bin/python" ]; then
    PYTHON_BIN=".venv/bin/python"
fi

echo -e "\n[1/6] Code Style & Lint (ruff)..."
if command -v ruff &> /dev/null; then
    ruff check .
elif [ -f ".venv/bin/ruff" ]; then
    .venv/bin/ruff check .
else
    echo "Ruff not found, skipping lint."
fi

echo -e "\n[2/6] Test Suite (pytest)..."
$PYTHON_BIN -m pytest tests/

echo -e "\n[3/6] Schema Documentation Sync..."
$PYTHON_BIN scripts/generate_schema_registry.py --check

echo -e "\n[4/6] Performance Limits & Benchmark Regression Guard..."
$PYTHON_BIN scripts/generate_benchmark_report.py --check

echo -e "\n[5/6] Package Build (sdist & wheel)..."
rm -rf dist/ build/ *.egg-info
if command -v uv &> /dev/null; then
    uv build --offline
elif $PYTHON_BIN -m build --version &> /dev/null; then
    $PYTHON_BIN -m build --no-isolation
else
    $PYTHON_BIN -m pip install --quiet build
    $PYTHON_BIN -m build
fi

echo -e "\n[6/6] Package Integrity & Bundled Asset Verification..."
WHEEL_DIR="${WHEEL_DIR:-dist}"
$PYTHON_BIN -c "
import glob
import sys
import zipfile
from pathlib import Path

wheel_dir = Path('${WHEEL_DIR}')
wheels = sorted(glob.glob(str(wheel_dir / '*.whl')))
if not wheels:
    print(f'[-] Error: No wheel found in {wheel_dir}/')
    sys.exit(1)

wheel = wheels[0]
with zipfile.ZipFile(wheel, 'r') as z:
    names = set(z.namelist())

expected_recipes = sorted(
    f'cyguide/content/recipes/{p.relative_to(\"content/recipes\").as_posix()}'
    for p in Path('content/recipes').rglob('*.toml')
)
if not expected_recipes:
    print('[-] Error: No recipe TOML files found under content/recipes/')
    sys.exit(1)

expected_styles = sorted(
    f'cyguide/ui/styles/{p.name}'
    for p in Path('cyguide/ui/styles').glob('*.tcss')
)
if not expected_styles:
    print('[-] Error: No TCSS files found under cyguide/ui/styles/')
    sys.exit(1)

required_assets = [
    *expected_styles,
    *expected_recipes,
]

missing = [a for a in required_assets if a not in names]
if missing:
    print(f'[-] Error: Built wheel is missing required assets: {missing}')
    sys.exit(1)

unexpected = sorted(
    n for n in names
    if n.split('/', 1)[0] in {'content', 'tests', 'examples'}
    or n.rsplit('/', 1)[-1] in {'atlas.json', 'birch.json'}
)
if unexpected:
    print(f'[-] Error: Built wheel contains unexpected files: {unexpected}')
    sys.exit(1)

print(f'[+] Wheel verification passed: {wheel}')
print(f'[+] All {len(required_assets)} required bundled assets & recipes are present.')
"

echo -e "\n========================================================"
echo " ✓ PREFLIGHT SUCCESS: Codebase is 100% ready for release!"
echo "========================================================"
