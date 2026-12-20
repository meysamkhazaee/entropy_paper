#!/bin/sh
# Builds work/tex/main.pdf with Tectonic 0.17.0 (binary in work/tools, from github.com/tectonic-typesetting/tectonic).
cd "$(dirname "$0")" && mkdir -p ../../work/tex && exec ../../work/tools/tectonic --keep-logs --outdir ../../work/tex main.tex
