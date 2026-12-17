#!/bin/bash
# REAL TUNER. How well the first DVB-S2 tuning works after a scan left the card on a DVB-S2 transponder without a lock (Patch 5).
#   scripts/test-first-tuning.sh LE-DVBS-BINARY [ROUNDS]     about 75 s a round
# Each round: scan 13E 10757 and 10774, then watch CT 24 HD for 60 s. Good: a lock in less than 2000 ms, with data.
# Before Patch 5 (2026-12-17): 5 good of 12.
N=$(realpath "${1:?le-dvbs binary missing}"); n=${2:-12}; good=0
for r in $(seq "$n"); do
  pgrep -x le-dvbs >/dev/null && { echo "a viewer is running, stopped" >&2; exit 3; }
  timeout 100 "$N" scan 0130 10757,10774 >/dev/null 2>&1
  line=$(timeout 90 "$N" zapbench 60 "CT 24 HD" 2>&1 | grep -aE "^CT 24" | awk -F'|' '{split(substr($1,28),a," "); split($NF,d," "); print a[1], d[1]}')
  read -r lock video <<<"$line"
  if [[ $lock =~ ^[0-9]+$ && $lock -lt 2000 && $video != v0 ]]; then good=$((good+1)); fi
  echo "round $r: lock ${lock:-none} ms, ${video:-no data}"
done
echo "$good of $n good"
