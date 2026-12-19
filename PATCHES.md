# Patched `stb0899` driver — what is in this repo

> **Card:** **TechniSat SkyStar USB 2 HD CI** · USB **`14f7:0001`**

Source: [`stb0899-module/`](stb0899-module/) — built by `scripts/install-skystar-driver.sh`  
Install path: `/lib/modules/$(uname -r)/updates/skystar/stb0899.ko`

This is **not** the stock Ubuntu kernel driver. The repo ships **one out-of-tree module** with **three tested fixes** and four newer ones (Patches 4 to 7, see the state of each), applied on top of the community DVB-S2 patch.

---

## Patch 1 — DVB-S2 lock (required)

| | |
|--|--|
| **Problem** | Stock Linux `stb0899` cannot lock **DVB-S2** on TechniSat **`14f7:0001`** — no tune, empty scan |
| **Fix** | Community demod patch (OSMC / VDR Portal lineage), never merged to mainline |
| **Tested** | ✅ DVB-S2 tune, FTA playback, minisatip Sat>IP, DVBViewer, TransEdit |

Without this patch the card is **useless for DVB-S2**.

---

## Patch 2 — Signal strength & SNR scale (included, tested)

| | |
|--|--|
| **Problem** | Stock driver returns **small raw values** (~177–500) instead of DVB API **0–65535**. minisatip divides by 256 (`>> 8`) for Sat>IP → clients showed **~1–2 %** while video played fine |
| **Fix** | `stb0899_to_strength_scale()` and `stb0899_to_snr_scale()` in `stb0899_drv.c` — map RF level and C/N to **0–65535** |
| **Tested** | ✅ DVBViewer & TransEdit show **realistic signal/SNR** after reinstall + reboot |

Functions (search in source):

```c
stb0899_to_strength_scale()  /* dBm/10 → 0..65535 */
stb0899_to_snr_scale()       /* C/N dB/10 → 0..65535 */
```

### Without minisatip (direct DVB apps)

The patch uses the **standard Linux DVB scale (0–65535)**. TVHeadend, VDR, Kaffeine, etc. should show **normal 0–100 %** — not 500 % and not 2 %.

Only **minisatip** does an extra `>> 8` internally for the Sat>IP protocol (0–255 wire format). That is **not** in the driver.

---

## Patch 3 — DVB-S2 SNR calibration (+10.08 dB measured 2026-12-18; was +6 dB; lowered by Patch 8)

**2026-12-18:** measured side by side against a Vu+ box (OpenWebif `/api/signal`) on 15 DVB-S2 transponders of 23.5E,
19.2E and 13E: the raw estimate `10*log10(quant^2/est)` is 3.3-5.0 dB where the box shows 12.5-16.4 dB, so +6 dB was
2.7-4.9 dB short. The raw value does not follow the box between transponders (r = -0.01), so the shift is the median
(+10.08 dB) and the reading is right in size only: sigma 1.1 dB, worst 2.5 dB against the box. DVB-S (`stb0899_cn_tab`)
was within -0.2..+1.1 dB of the box and stays. The driver now also fills the DVBv5 statistics `DTV_STAT_CNR` (dB) and
`DTV_STAT_SIGNAL_STRENGTH` (dBm). Data and method: Le-DVBS-Viewer `docs/measure/snr-calibration-2026-12-18*.json`,
`docs/design/signal-values.md`.

Before 2026-12-18:

| | |
|--|--|
| **Problem** | After Patch 2, signal % looked realistic (~70 %) but **SNR stuck ~25 %** while TransEdit MER on the same TP showed **~11–12 dB**. STB0899 `UWP_ESN0` hardware estimate runs **~6 dB low** vs analyzer tools |
| **Fix** | `stb0899_calibrate_snr_db10()` — adds **+6.0 dB** to DVB-S2 Es/N0 before `stb0899_to_snr_scale()` |
| **Tested** | ✅ minisatip / DVBViewer SNR now tracks TransEdit MER on Astra 23.5°E / 19.2°E TPs |

```c
stb0899_calibrate_s2_cn_db100()  /* + STB0899_S2_CN_OFFSET_DB100 (1008) in dB/100 units */
```

Verify symbol:

```bash
modinfo -F description /lib/modules/$(uname -r)/updates/skystar/stb0899.ko   # "... SNR +10.08dB + DVBv5 stats"
```

**Note:** Strength (Patch 2) unchanged. Calibration applies to **DVB-S2 Es/N0 path only** (not `est==1/2` saturation cases).

---

## Patch 4 — Symbol rates from 1000 ksym/s (installed and tested 2026-12-17)

| | |
|--|--|
| **Problem** | The driver announces 5–45 Msym/s, so `dvb_core` refuses every transponder below 5000 ksym/s before the chip is asked |
| **Fix** | `.symbol_rate_min = 1000000` in `stb0899_drv.c`. `stb0899_search()` already accepts 1–45 Msym/s and has its own clock setting up to 5 Msym/s |
| **Tested** | Kernel 7.0.0-48-generic: 13E 11051.3 H, DVB-S2, 4938 ksym/s locks and delivers a station in 3.6 s; 19.2E 11603.75 V, DVB-S, 2200 ksym/s locks. 19.2E 11696.8 V, DVB-S2, 2915 ksym/s does not lock in 60 s. The narrow ones on 23.5E do not lock; KingOfSat lists no stations there |

Known risk: the search is 10 MHz wide, so a neighbouring transponder may be caught instead of a narrow one.

Test: scan Astra 23.5°E, where 22 transponders were refused before, and compare the result with the transponder list.

---

## Patch 5 — Decoder reset before every DVB-S2 search (experiment, installed and tested 2026-12-17)

| | |
|--|--|
| **Problem** | After a scan that ended on a DVB-S2 transponder without a lock, the next DVB-S2 station often does not lock at once: 5 of 12 rounds good, 6 recovered later, 1 not within 60 s |
| **Hypothesis** | The LDPC decoder keeps a bad state. The driver resets it (`FRESLDPC`) only on the way to DVB-S, never between two DVB-S2 tunings. Not proven |
| **Change** | `stb0899_set_delivery()` sets and clears `FRESLDPC` for every DVB-S2 search |
| **Tested** | Kernel 7.0.0-48-generic, `scripts/test-first-tuning.sh`: 5 of 12 good before, 17 of 24 with it, later that day 32 of 32. Kept. A miss still happens, so the hypothesis is not proven |

Test: `scripts/test-first-tuning.sh LE-DVBS-BINARY 12`. If it is not clearly better than 5 of 12, the change is removed again.

---

## Patch 6 — Search limits in real time (installed, loaded since 2026-12-18 23:54)

| | |
|--|--|
| **Problem** | A DVB-S2 search without a signal holds the tuner far longer than the limits in the code. The loops count 10 ms a round; a round takes about 43 ms, because every register is read over USB. `dvb_core` holds the frontend lock meanwhile, so nothing else can be tuned |
| **Measured before** | `scripts/search-time.py dead`, LNB without power: 1500 ksym/s 43.3 s, 2915 22.0 s, 7500 13.6 s, 12000 5.1 s, 27500 2.1 s; DVB-S 1500 22.2 s, 2915 7.1 s. Linear in the number of rounds. After a false lock the retries can add more than a minute |
| **Fix** | `stb0899_dvbs2_get_dmd_status()`, `stb0899_dvbs2_get_fec_status()` and `stb0899_check_data()` compare with `jiffies`. At least 750 ms for the demodulator and 200 ms for the FEC, which is what fast transponders really had |
| **Are the limits long enough?** | 13E 11051.3 H, 4938 ksym/s, asked for up to 4.8 MHz beside the carrier: 37 of 42 searches locked, all 37 within 2.3 s, of which 0.9 s is setting up. The limit is 2.5 s for each spectrum inversion |
| **Test** | `scripts/search-time.py dead --limit` (fails with the old driver), `scripts/search-time.py lock 4 11051.3 H S2 4938 6,4,2,0,-2,-4 2` |

**Measured after 2026-12-19** (`search-time.py dead --limit`): DVB-S2 1500 ksym/s 10.83 s (was 43.3), 2915 5.79 s (22.0),
4938 5.79 s, 7500 3.81 s (13.6), 12000 2.28 s (5.1), 27500 2.28 s: all within the limits. Not covered: **DVB-S** 1500 ksym/s
24.55 s (limit 6) and 2915 6.96 s (limit 4) are still late, its search loops count rounds as well. At 22000 ksym/s DVB-S2 the
script printed "LOCK?!" with the LNB unpowered: a lock bit without a signal, to be explained.

`/sys/module/stb0899/parameters/last_search` says what the last search did: time, result, the lock bits that were seen.

---

## Patch 7 — Timing loop gain below 5 Msym/s (experiment, REMOVED 2026-12-19)

| | |
|--|--|
| **Problem** | 19.2E 11696.8 V, DVB-S2 QPSK 3/4, 2915 ksym/s (KingOfSat: 6 services) never locks, asked for from -1.2 to +2 MHz. The LNB is only 0.1 MHz off there |
| **Hypothesis** | `stb0899_dvbs2_set_btr_loopbw()` uses whole Msym/s: 2915 counts as 2, so the loop gets KBTR1=4, KBTR0=1 instead of 6 and 2. Not proven |
| **Change** | Exact symbol rate below 5 Msym/s. Faster transponders keep their values |
| **Test** | `scripts/search-time.py lock 3 11696.8 V S2 2915 0 3`. If it still does not lock, the change is removed again |
| **Result 2026-12-19** | Loaded since the reboot of 2026-12-18. 11696.8 V 2915: 0 of 12 locks (asked 0, +-1, +2 MHz), 5.9 s each; the control 11778 V 29499 on the same port locked in 1.07 s. 13E 11051.3 H 4938 (also below 5 Msym/s): 17 of 21 on the transponder (carrier +1.2..+1.4 MHz, LNB offset), 4 on a neighbour at -4.6 MHz, 1.5-1.7 s; before the patch 37 of 42 within 2.3 s. No gain, so it is reverted (the .c change only); whether 11696.8 V still transmits is not verified (the Vu+ list has no frequencies) |

---

## Install / reinstall

```bash
sudo bash scripts/install-skystar-driver.sh
sudo reboot
./scripts/start-minisatip.sh
```

Driver only, without minisatip, udev or TBS changes: `bash scripts/install-patch-only.sh` (`--restore` puts the previous driver back), then reboot.

After kernel update — run the same (`install-skystar-driver.sh` rebuilds from `stb0899-module/`).

---

## Verify patches are active

```bash
modinfo stb0899 | grep updates/skystar
strings /lib/modules/$(uname -r)/updates/skystar/stb0899.ko | grep -E 'stb0899_to_strength_scale|stb0899_calibrate_snr'
```

With a locked transponder:

```bash
curl -s http://127.0.0.1:8080/state.json | python3 -m json.tool
```

**Expected:** `strength` ~60–80 % and `snr` ~45–55 % on a good DVB-S2 TP (aligned with ~11 dB MER), **not** stuck at 1–2 or ~25 % SNR alone.

Full test: [TEST-SCENARIOS.md](TEST-SCENARIOS.md) Test 5c.

---

## Patch 8 — C/N never above the Vu+ box (built 2026-12-19, installed, loads at the next reboot)

| | |
|--|--|
| **Problem** | With Patch 3 (+10.08 dB, the median) 8 of 19 measured transponders showed more than the Vu+ box on the same dish, up to +1.53 dB; live on Nova Sport 2 HD 15.6 dB against the box's 14.1-14.3. Operator 2026-12-19: never more than the box, rather less |
| **Fix** | `STB0899_S2_CN_OFFSET_DB100` 1008 to 800 (smallest box-minus-raw 8.55 dB, 0.5 dB margin); new `STB0899_S_CN_OFFSET_DB100` -50 for the DVB-S table (it was up to +0.07 dB above) |
| **Test** | `scripts/check-cn-below-box.py <app>/docs/measure/snr-calibration-2026-12-18*.json`: old values 8 of 19 above (exit 1), new 0 of 19, ours minus box -4.55..-0.43 dB. Live after the reboot: the app's C/N against `/api/signal` |

---

## Patch 9 — DVB-S search limit in real time (built 2026-12-19, installed, loads at the next reboot)

| | |
|--|--|
| **Problem** | Patch 6 covered only DVB-S2. A DVB-S search without a signal still held the tuner 24.55 s at 1500 ksym/s and 6.96 s at 2915 (`search-time.py dead --limit`, 2026-12-19) |
| **Fix** | `stb0899_dvbs_algo()` sets a deadline of 2 s + 4500 ms per Msym/s (1500: 5.0 s, 2915: 3.5 s, 7500: 2.6 s); the timing, carrier and data zig-zags and the sub-range loop stop there. A carrier that is found locks as before |
| **Test** | `scripts/search-time.py dead --limit` after the reboot: DVB-S 1500 within 6 s, 2915 within 4 s; DVB-S 27500 and 7500 must still lock on real transponders (`lock 2 11317 V S 22000`) |

---

## Do not use

- Stock unpatched `stb0899` from the kernel for DVB-S2 on this card
- minisatip `-M 0,0` to fake 100 % — proper fix is this driver patch (included in repo)
