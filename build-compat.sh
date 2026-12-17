#!/bin/bash
set -o pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT" || exit 1

LOG="${1:-build.log}"
JOBS="${JOBS:-$(nproc)}"

time make -k -j"$JOBS" ARCH=i386 \
    LD="$ROOT/ld-compat" \
    AS='as --32' \
    ROOT_DEV=FLOPPY \
    bzImage 2>&1 | tee "$LOG"

rc=$?

echo
echo "========== Error Summary =========="
grep -E 'error:|undefined reference|Error:' "$LOG" |
    sed "s|$ROOT/||g" |
    sort | uniq -c | sort -nr

exit "$rc"
