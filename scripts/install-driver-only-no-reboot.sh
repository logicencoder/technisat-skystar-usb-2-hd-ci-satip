#!/bin/bash
# Install pre-built patched stb0899 only — NO reboot, NO modprobe loops, NO USB reset.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KVER="$(uname -r)"
KO="$ROOT/stb0899-module/stb0899.ko"
DEST="/lib/modules/${KVER}/updates/skystar"

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  echo "Run: sudo bash $0"
  exit 1
fi

if [[ ! -f "$KO" ]]; then
  echo "✗ Missing $KO — build first:"
  echo "  make -C $ROOT/stb0899-module -j\$(nproc)"
  exit 1
fi

if [[ ! -f /lib/firmware/dvb-usb-az6027-03.fw ]]; then
  echo "⚠ WARNING: /lib/firmware/dvb-usb-az6027-03.fw missing"
  echo "  Install: apt install firmware-linux-nonfree"
fi

echo "→ Installing patched stb0899.ko → $DEST/"
install -d "$DEST"
install -m 0644 "$KO" "$DEST/stb0899.ko"

echo "→ udev + modprobe + modules-load"
install -m 0644 "$ROOT/scripts/70-skystar-usb.rules" /etc/udev/rules.d/70-skystar-usb.rules
install -m 0644 "$ROOT/scripts/skystar-no-tbs.conf" /etc/modprobe.d/skystar-no-tbs.conf
install -m 0644 "$ROOT/scripts/skystar-modules-load.conf" /etc/modules-load.d/skystar.conf
udevadm control --reload-rules
udevadm trigger
depmod -a

echo ""
echo "=== DONE (no reboot performed) ==="
echo ""
echo "After YOU reboot + plug SkyStar (14f7:0001), verify:"
echo "  modinfo stb0899 | grep updates/skystar"
echo "  strings /lib/modules/${KVER}/updates/skystar/stb0899.ko | grep stb0899_to_strength_scale"
echo "  lsusb | grep 14f7"
echo "  ls /dev/dvb/adapter0/"
