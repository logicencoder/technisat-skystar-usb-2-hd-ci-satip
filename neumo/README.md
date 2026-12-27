# SkyStar USB 2 HD CI on neumo-drivers

[neumo-drivers](https://github.com/deeptho/neumo-drivers) (branch `deepthought`, tested at `a0322ce`) give the
TBS 5590 spectrum, I/Q constellation and blind scan. They replace the kernel's `dvb_core`, so the stock
`dvb_usb_az6027`, `dvb_usb` and our `stb0899` (../stb0899-module, built on the stock core) no longer load.
This folder builds both again on neumo's core:

| File | What |
|---|---|
| `az6027.c`, `az6027.h` | Linux v7.0 `drivers/media/usb/dvb-usb/az6027.*`; three lines changed to neumo's dvb-usb API (`neumo_dvb_usb_device_init/exit`, `neumo-dvb-ca-en50221.h`) |
| `neumo-names.h` | stock type names (`dvb_frontend`, `dvb_usb_device`, …) mapped to neumo's `neumo_*` names, force-included by `Makefile` only |
| `Makefile` | builds `dvb-usb-az6027.ko` and `stb0899.ko` (sources linked from ../stb0899-module, `-DSKYSTAR_NEUMO`) against `$(NEUMO)/Module.symvers`; `stb6100` comes from neumo |
| `patches/neumo-a0322ce-kernel-7.0-vb2.patch` | neumo-drivers on Ubuntu 7.0.0-48: `vb2_ops` lost `wait_prepare/wait_finish` already in 7.0 (neumo guards at 7.1) |

## Install (order matters)

```
cd ~/sat-viewer/neumo-drivers && git apply ~/sat-viewer/skystar-driver/neumo/patches/neumo-a0322ce-kernel-7.0-vb2.patch
make -j$(nproc) && make install
cd ~/sat-viewer/skystar-driver/neumo && make install
```

Remove every other copy of `si2183`, `av201x`, `dvb-usb-tbs5590` in `/lib/modules/$(uname -r)/updates` first, then
**reboot**. Do not swap the modules live: on 2026-12-19 `rmmod si2183` (old, stock-core build) failed "in use",
`modprobe neumo_dvb_usb_tbs5590` then bound the old si2183 to neumo's frontend structs and `rmmod` oopsed in
`si2183_remove`. A live swap is only safe when every old module is really gone (`lsmod`, `/sys/module/*/srcversion`).

Check: `cat /sys/module/dvb_core/info/version` shows `type = "neumo"`.

## Fixed driver issue: si2183 resume right after power-down (TBS 5590, 2026-12-19)

Closing the frontend and opening it again within about 1 ms failed: `si2183_sleep` sends POWER_DOWN (0x13), the next
`si2183_init` (fw_loaded) sends 0xc0 0x12 and then the resume 0xc0 0x06, which times out after 500 ms (-110); set_tone
then fails with -110 too, and the scan shows "Connection timed out (os error 110)". Le DVBS Viewer hits it when a
playing channel hands the tuner to a scan (play CT 24 HD on 23.5E, then scan 19.2E: kernel log 22:27:30, gap 0.4 ms).
Kernel log since boot, all 19 reopens: gap 0.3-1.3 ms after the sleep -> 6 of 7 failed; gap 60 ms or more -> 11 of 11
worked.

Fix: `patches/neumo-a0322ce-si2183-wake-guard.patch` (on top of the kernel-7.0 patch): `si2183_sleep` stores the time of
the POWER_DOWN, `si2183_init` waits until 100 ms have passed since it before the power-up. Built and installed
2026-12-19 22:33 (`updates/neumo/frontends/si2183.ko`, srcversion ADD0CB948C0DBF3E503744F, one copy); active after
the next reboot. Check after the reboot: `cat /sys/module/si2183/srcversion` shows ADD0CB..., the play-then-scan
sequence above gives 0 lines `set_tone failed=-110` in `journalctl -k`.

## Fixed: si2183 spectrum segments are levelled (TBS 5590, 2026-12-25)

`si2183_spectrum_get` joins 50 MHz FFT segments that are measured after the tuner's AGC, so an empty segment stood several
dB above its neighbours and looked like a carrier. Patch `patches/neumo-a0322ce-si2183-spectrum-level-quiet-log.patch`
(srcversion si2183 `AE76C3AB15812FEF7160187`), parameter `si2183_spectrum_level`: 0 as before, 1 corrected by the AGC,
2 the first segment corrected by the AGC, the others matched where they overlap (default since 2026-12-25 evening; active after the next restart). Measured after the reboot, 13E H 11950-12150 MHz, `le-dvbs sweep --no-list 0130 H 11950-12150`:

| level | step at 12050 MHz | step at 12100 MHz | sweep |
|---|---|---|---|
| 0 | 6.2 dB | 9.1 dB | 21.1 s (false carriers are tried) |
| 1 | none | 2.5 dB | 12.8 s |
| 2 | < 0.8 dB | < 0.8 dB | 13.1 s |

Level 2 does not drift: 13E H 11700-12750 MHz (21 segments), difference to level 1 14.8 dB at the first and 15.4 dB at the last
segment, 18 of 18 carriers at both levels. The constant 14 dB was the missing AGC value of the first segment, now added.

Normal reception: ZDF HD lock 283 ms, quiet kernel log. A clean build for a kernel that does not run needs `make -j1`.

## Fixed: the card was gone after an unplug; register writes unchecked (TBS 5590, 2026-12-27)

Patch `patches/neumo-a0322ce-tbs5590-replug-lnb.patch`, test `python3 neumo/tests/tbs5590_test.py PATH/tbs5590.c` (no
hardware; 6 of its 10 lines fail on the old source).

- Unplugged while the PC runs and plugged in again, the chip answered ("Si2183 successfully attached"), then "no
  frontend was attached". `/sys/module/si2183/refcnt` was -1: both frontends give a reference of si2183 back at a
  disconnect, the attach took only one, so `try_module_get` refused it until the next boot. Now it takes two.
  **Never `rmmod si2183` while the count is -1**; only a reboot clears it.
- LNB voltage, RF input, TS and LED registers: read, changed and written without the lock and without looking at
  errors; after a failed read old memory was written into the FPGA. Now one lock over the whole change, nothing is
  written after a failed read, the error is returned and logged ("tbs5590: register 0x.. not changed").
- `ecp3_write` read one byte past its buffer at every write.

Installed 2026-12-27, srcversion tbs5590 `260E745C9498B0EC3B9CD70`, active after the next reboot. Not proven: that this
was the cause of the silent LNB of 12:59:45. Check after the reboot: refcnt of si2183 is not negative, the frontend
returns after an unplug.

## Driver behaviour: a blind search holds the frontend semaphore (TBS 5590, 2026-12-19)

During a blind search (`DTV_ALGORITHM` blind) the neumo frontend thread holds `fepriv->sem`, and when nothing
locks it sets `DVBFE_ALGO_SEARCH_AGAIN` and searches again every HZ/2. Every ioctl that takes the semaphore
(`FE_READ_STATUS`, `FE_SET_PROPERTY`, the release's tone and voltage off) waits meanwhile: a cut hump at
13°E 11847 H held `FE_READ_STATUS` 54 s. Only `FE_GET_EVENT`, `poll()` and `FE_ALGO_CTRL` (`DTV_STOP`) skip it
(`neumo-dvb-frontend.c` `dvb_frontend_do_ioctl`). Le DVBS Viewer therefore reads the lock of a blind search
from the event queue (a tuning resets the status to 0, so a lock always adds an event) and sends `DTV_STOP`
before the next tuning and before the release (`dvb-hw/src/frontend.rs` `search_locked`, `end_search`).

After such a `DTV_STOP` the kernel log shows once `si2183_cmd_execute_unlocked:166 error bit was set
cmd->args[0]=0xc2` / `read_status failed=-121`: the thread reads the DVB-S2 status of a search that was cut
off. The next tuning locks normally (4 of 4 cases, ZDF HD afterwards: lock 290 ms, 10.0 MB in 8 s). A clean
fix belongs in the driver: skip `read_status` after a search that `task_should_stop` ended.
