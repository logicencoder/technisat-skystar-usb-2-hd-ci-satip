#!/bin/bash
# Build the patched stb0899 for the running kernel and put it in place of the installed one. Nothing else:
# no minisatip, udev or TBS changes.
#   scripts/install-patch-only.sh            build and install (asks for the sudo password)
#   scripts/install-patch-only.sh --build    only build
#   scripts/install-patch-only.sh --restore  put the driver back that was there before the first run
# It takes effect after a reboot. Never unload the running driver (rmmod, modprobe -r): after the
# tuner was replugged that stops the kernel, see KERNEL-7-VERIFICATION.md.
set -euo pipefail
cd "$(dirname "$0")/.."
kernel=$(uname -r)
build=$HOME/.cache/skystar-stb0899/$kernel
target=/lib/modules/$kernel/updates/skystar/stb0899.ko
before=$HOME/.local/share/skystar-stb0899/before-$kernel.ko

if [[ $EUID -eq 0 ]]; then
  echo "Run it without sudo; it asks for the password when it installs." >&2
  exit 1
fi

put() {
  sudo install -Dm644 "$1" "$target"
  sudo depmod -a "$kernel"
  cmp "$1" "$target"
  [[ "$(modinfo -n stb0899)" == "$target" ]] || { echo "The kernel would load $(modinfo -n stb0899) instead." >&2; exit 1; }
  echo "Installed: $target"
  echo "Reboot now. Do not unload the driver by hand."
}

case "${1:-}" in
--restore)
  [[ -f "$before" ]] || { echo "Nothing to put back for $kernel." >&2; exit 1; }
  put "$before"
  ;;
"" | --build)
  mkdir -p "$build"
  cp stb0899-module/{Makefile,*.c,*.h} "$build/"
  make -C "$build" KVERSION="$kernel" PWD="$build" all
  case "$(modinfo -F vermagic "$build/stb0899.ko")" in
  "$kernel "*) ;;
  *) echo "Built for another kernel." >&2; exit 1 ;;
  esac
  [[ -z "${1:-}" ]] || exit 0
  if [[ -f "$target" && ! -f "$before" ]] && ! cmp -s "$target" "$build/stb0899.ko"; then
    install -Dm644 "$target" "$before"
  fi
  put "$build/stb0899.ko"
  ;;
*)
  echo "usage: $0 [--build | --restore]" >&2
  exit 2
  ;;
esac
