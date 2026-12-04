#!/usr/bin/env bash
# number of Defects4J dev bugs extracted so far
cd "$(dirname "$0")" && ../../work/method/.venv/bin/python -c "import dev; print(len(dev.paths('d4jdev')))"
