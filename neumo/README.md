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

## Open driver issue: si2183 spectrum segments are not levelled (TBS 5590, 2026-12-19)

`si2183_spectrum_get` builds the spectrum from 50 MHz FFT segments (±25 MHz around each firmware tuning,
`si2183_get_spectrum_scan_fft_one_band`). Each level is the raw FFT power (`read_data/0x6400 - 26605`), with no
correction for the RF AGC the firmware chose for that segment, so one segment can sit several dB above its neighbours.
Hot Bird 13E H: with segments on the 12000 + 50n grid the segment 12050.9-12100.9 MHz reads -48.0 dB against
-53.9 / -56.9 dB beside it, steps of +5.9 / -8.4 dB within one bin (two runs, identical). With the range starting
at 12025 the same 12075 MHz reads -55.2 dB, the noise floor: it is not a carrier. Le DVBS Viewer then tries two
blind tunes there (no lock, 2 x 4 s). Fix (needs a module rebuild and a reboot, operator's OK): read the AGC
(command 0x8a, as `si2183_signal_power_dbm`) per segment and add it to that segment's levels, or hold the AGC fixed
during the spectrum scan. Criterion: on the 12000 grid no step above 2 dB at a segment edge outside carriers.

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
