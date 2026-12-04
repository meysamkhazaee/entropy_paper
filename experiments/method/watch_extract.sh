#!/usr/bin/env bash
# Extract full-run Defects4J bugs as they finish, until all 388 are extracted or the run stops.
HERE=$(cd "$(dirname "$0")" && pwd)
EP=$(cd "$HERE/../.." && pwd)
SRC=$EP/work/d4j/results
OUT=$EP/work/method/features_full
while true; do
  "$HERE/extract_all.sh" "$SRC" 3 "$OUT" || echo "extract_all failed rc=$?"
  n=$(ls "$OUT"/defects4j/{Chart,Closure,Lang,Math,Mockito,Time}/v*.npz 2>/dev/null | grep -vc tmp)
  echo "$(date '+%F %T') extracted $n"
  [ "$n" -ge 388 ] && break
  sleep 300
done
