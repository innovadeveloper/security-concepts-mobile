#!/bin/bash
# Laboratory UI helper for the example app over ADB.
# Usage: ADB_SERIAL=<serial> tools/lab/device_ui.sh dump
#        ADB_SERIAL=<serial> tools/lab/device_ui.sh tap "<text or content-desc>"
set -u
S=${ADB_SERIAL:?Set ADB_SERIAL to the device serial}
dump() { adb -s "$S" shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1; adb -s "$S" shell cat /sdcard/ui.xml; }
if [ "${1:-}" = dump ]; then dump | grep -o '\(text\|content-desc\)="[^"]*"' | grep -v '=""'; exit; fi
[ "${1:-}" = tap ] || { echo "usage: $0 dump | tap <label>" >&2; exit 2; }
point=$(dump | python3 -c '
import re, sys
xml, label = sys.stdin.read(), sys.argv[1]
for node in re.finditer(r"<node [^>]*>", xml):
    n = node.group(0)
    if "\"" + label + "\"" in n:
        a = list(map(int, re.findall(r"\d+", re.search(r"bounds=\"([^\"]*)\"", n).group(1))))
        print((a[0] + a[2]) // 2, (a[1] + a[3]) // 2)
        break
' "$2")
[ -n "$point" ] || { echo "NOT FOUND: $2" >&2; exit 1; }
adb -s "$S" shell input tap $point
