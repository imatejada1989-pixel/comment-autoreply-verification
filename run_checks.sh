#!/bin/sh
# Regenerates the sample decisions, runs the invariant checker and the tests, and rebuilds the demo page.
set -e
cd "$(dirname "$0")"
python3 autoreply.py --mode draft --out samples/decisions_draft.json
python3 autoreply.py --mode published --out samples/decisions_published.json
python3 check_invariants.py
python3 -m unittest discover -s tests -v
python3 build_demo.py
