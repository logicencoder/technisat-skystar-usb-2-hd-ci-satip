# SkyStar kernel 6.8 and 7.0 verification

Historical comparison: Ubuntu 24.04, kernel 6.8.0-124-generic, is documented in [TESTED-ENVIRONMENT.md](TESTED-ENVIRONMENT.md). A separate build for 6.8.0-149-generic compiled successfully, but live tuning on that exact build was not verified. The 7.0 test below verifies local Linux DVB capture; it does not rerun the older SAT>IP client matrix.

Validated device: TechniSat SkyStar USB 2 HD CI, USB ID 14f7:0001.
Validated host: Enigma2, Ubuntu 26.04.1 x86_64, kernel 7.0.0-48-generic.
The historical 6.8 module files cannot be loaded on the 7.0 kernel.
Build against the headers of the kernel intended for boot. Check vermagic
before installation and compare the loaded srcversion after boot.

For patch-only maintenance, install the built stb0899 module into
`/lib/modules/<kernel>/updates/skystar/` and refresh module dependencies
for that kernel. Verify selection with modinfo. This deployment leaves the
distribution module available as a fallback and does not require the helper's
TBS, minisatip or udev changes. Avoid live removal of AZ6027 on a machine that
must remain available. A prior live removal on another machine produced a
kernel fault. Schedule the activation reboot separately.

Enigma2 loaded patch srcversion 67326FCB08A704699ACB949 after the operator
rebooted. An unsigned out-of-tree module warning was recorded. Do not assume
the same module will load under a different signing policy.

Live verification: fixed input 2, Astra 23.5E, 12344 MHz H, DVB-S2/8PSK,
29900 ksym/s, FEC 3/4, Pilot ON. Repeated lock and 57,065,520 captured bytes.
Discover service IDs from the received PAT/SDT. CT24 HD had ID 8003 on this
capture, while an external listing yielded an unusable ID for this setup.
Inputs 3 and 4 and long-duration stability were not verified.

## Why the running driver must not be unloaded

After the tuner was replugged twice, `lsmod` showed the use count -1 for stb0899
and stb6100: `dvb_attach` takes no reference here, but detaching drops one.
`rmmod` then reaches `BUG_ON(ret < 0)` in `try_release_module_ref`. Put the new
file in place, run `depmod` and reboot. `scripts/install-patch-only.sh` does the
first two steps.
