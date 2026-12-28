#!/bin/bash
# Laboratory: snapshot memory mappings (permissions + path) and thread names of the
# example app as root, to diff a clean process against one with an attached agent.
# Usage: tools/lab/process_snapshot.sh <serial> <output-prefix>
set -eu
S=$1; OUT=$2; PKG=${PKG:-com.example.adjoe_protections_example}
P=$(adb -s "$S" shell pidof "$PKG")
adb -s "$S" shell "su -c 'cat /proc/$P/maps'" | awk '{print $2, $6}' | sort | uniq -c > "$OUT.maps.txt"
adb -s "$S" shell "su -c 'for t in /proc/$P/task/*; do cat \$t/comm; done'" | sort | uniq -c | sort -rn > "$OUT.threads.txt"
echo "pid=$P maps=$(wc -l < "$OUT.maps.txt") threads=$(awk '{s+=$1} END {print s}' "$OUT.threads.txt")"
