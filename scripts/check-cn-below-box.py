#!/usr/bin/env python3
"""C/N the driver would show on measured transponders must not be above the Vu+ box (operator 2026-12-19:
"signal nesmie ukazovat viac nez box, radsej menej").
  scripts/check-cn-below-box.py CALIBRATION.json...
Reads STB0899_S2_CN_OFFSET_DB100, STB0899_S_CN_OFFSET_DB100 and stb0899_cn_tab from stb0899-module/stb0899_drv.c,
replays the raw values of Le-DVBS-Viewer docs/measure/snr-calibration-*.json (written by its snr-calibration.py).
Exit 1 when any transponder would show more than the box."""
import json, math, re, statistics as st, sys
from pathlib import Path

src = (Path(__file__).resolve().parent.parent / "stb0899-module/stb0899_drv.c").read_text()

def define(name):
    m = re.search(rf"#define\s+{name}\s+\(?(-?\d+)\)?", src)
    return int(m.group(1)) if m else 0

s2_off, s_off = define("STB0899_S2_CN_OFFSET_DB100"), define("STB0899_S_CN_OFFSET_DB100")
tab_src = re.search(r"stb0899_cn_tab\[\] = \{(.*?)\};", src, re.S).group(1)
tab = [(int(a), int(b)) for a, b in re.findall(r"\{\s*(-?\d+),\s*(\d+)\s*\}", tab_src)]

def lookup(val):  # same as stb0899_table_lookup: linear between the two neighbours, clamped at the ends
    if val <= tab[0][1]: return tab[0][0]
    if val >= tab[-1][1]: return tab[-1][0]
    for (r0, v0), (r1, v1) in zip(tab, tab[1:]):
        if v0 <= val <= v1:
            return r0 + (r1 - r0) * (val - v0) // (v1 - v0)

rows, bad = [], 0
for f in sys.argv[1:]:
    for r in json.load(open(f)):
        if not r.get("lock") or r.get("box_db") is None:
            continue
        if r.get("est") and r.get("quant"):
            ours = 10 * math.log10(r["quant"][0] ** 2 / st.median(r["est"])) + s2_off / 100
        elif r.get("nir"):
            ours = 10 * lookup(int(st.median(r["nir"]))) / 100 + s_off / 100
        else:
            continue
        diff = ours - r["box_db"]
        bad += diff > 0
        print(f"{r['sys']:6} {r['sat']} {r['freq']} {r['pol']} box {r['box_db']:5.2f} ours {ours:5.2f} diff {diff:+5.2f}{'  ABOVE' if diff > 0 else ''}")
        rows.append(diff)
if not rows:
    sys.exit("no measured transponders in the input")
print(f"S2 offset {s2_off / 100:+.2f} dB, DVB-S offset {s_off / 100:+.2f} dB: {len(rows)} transponders, {bad} above the box, "
      f"ours minus box {min(rows):+.2f}..{max(rows):+.2f} dB")
sys.exit(1 if bad else 0)
