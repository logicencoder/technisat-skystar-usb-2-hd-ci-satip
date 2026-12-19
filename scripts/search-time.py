#!/usr/bin/env python3
"""REAL TUNER. How long the stb0899 driver searches, with and without a signal. Close the viewer first.

  search-time.py dead [--limit]
      The LNB gets no power, so every frequency is dead. --limit: exit 1 when a search takes longer than LIMITS.
  search-time.py lock PORT GHZ_MHZ H|V S|S2 KSYM [OFFSET_MHZ,...] [ROUNDS]
      Search a real transponder, asked for OFFSET_MHZ beside its frequency. PORT is the DiSEqC port 1-4.
      Example: search-time.py lock 4 11051.3 H S2 4938 0,1,-1,2,-2 2

The driver searches with the frontend lock held, so the status request sent after the tuning returns when the search
is over. That is the measured time. The LNB power is off again at the end.
"""
import fcntl, os, signal, struct, sys, time

FE = "/dev/dvb/adapter0/frontend0"
TUNE, CLEAR, FREQUENCY, MODULATION, INVERSION, SYMBOL_RATE, FEC, DELIVERY = 1, 2, 3, 4, 6, 8, 9, 17
PILOT, ROLLOFF, SYSTEMS, LOCK = 12, 13, {"S": 5, "S2": 6}, 0x10
SET_TONE, SET_VOLTAGE = 0x6F42, 0x6F43
SEND_DISEQC, READ_STATUS = 0x40076F3F, 0x80046F45
SET_PROPERTY, GET_PROPERTY = 0x40106F52, 0x80106F53
VOLT13, VOLT18, VOLT_OFF, TONE_ON, TONE_OFF = 0, 1, 2, 0, 1

# ksym/s: longest time in seconds a search without a signal may take.
LIMITS = {"S2": {1500: 12, 2915: 7, 4938: 7, 7500: 5, 12000: 3, 22000: 3, 27500: 2.5}, "S": {1500: 6, 2915: 4, 7500: 3, 27500: 1}}


def properties(fd, request, pairs):
    import ctypes
    raw = bytearray(b"".join(struct.pack("=I12xI52xi", cmd, value, 0) for cmd, value in pairs))
    buf = (ctypes.c_char * len(raw)).from_buffer(raw)
    fcntl.ioctl(fd, request, struct.pack("@IP", len(pairs), ctypes.addressof(buf)))
    return [struct.unpack_from("=I", raw, 76 * i + 16)[0] for i in range(len(pairs))]


def search(fd, system, if_khz, ksym):
    """Seconds until the search is over, the lock, the offset of the found carrier in kHz."""
    properties(fd, SET_PROPERTY, [(CLEAR, 0), (DELIVERY, SYSTEMS[system]), (FREQUENCY, if_khz), (SYMBOL_RATE, ksym * 1000), (MODULATION, 0),
                                  (FEC, 9), (INVERSION, 2), (PILOT, 2), (ROLLOFF, 3), (TUNE, 0)])
    start = time.monotonic()
    time.sleep(0.05)  # the frontend thread takes over
    status = struct.unpack("=I", fcntl.ioctl(fd, READ_STATUS, b"\0" * 4))[0]
    took = time.monotonic() - start
    return took, bool(status & LOCK), properties(fd, GET_PROPERTY, [(FREQUENCY, 0)])[0] - if_khz


def dead(strict):
    late = False
    for system, rates in LIMITS.items():
        for ksym, limit in rates.items():
            fd = os.open(FE, os.O_RDWR)
            try:
                took, lock, _ = search(fd, system, 1_500_000, ksym)
            finally:
                os.close(fd)
            late |= took > limit
            print(f"{system:2} {ksym:6} ksym/s  {took:6.2f} s  limit {limit:4} s  {'LATE' if took > limit else 'ok'}{'  LOCK?!' if lock else ''}", flush=True)
            if lock:  # 2026-12-19 seen once at S2 22000 (0.88 s), not again in 9 tries: keep the driver's own account
                print("    last_search:", open("/sys/module/stb0899/parameters/last_search").read().strip(), flush=True)
    return 1 if late and strict else 0


def lock(port, mhz, pol, system, ksym, offsets="0", rounds="1"):
    khz, high, ksym = round(float(mhz) * 1000), float(mhz) >= 11700, int(ksym)
    if_khz = khz - (10_600_000 if high else 9_750_000)
    horizontal = pol.upper() == "H"
    fd = os.open(FE, os.O_RDWR)
    try:
        fcntl.ioctl(fd, SET_TONE, TONE_OFF)
        fcntl.ioctl(fd, SET_VOLTAGE, VOLT18 if horizontal else VOLT13)
        time.sleep(0.5)
        bits = 0xF0 | (int(port) - 1) << 2 | horizontal << 1 | high
        fcntl.ioctl(fd, SEND_DISEQC, bytes([0xE0, 0x10, 0x38, bits, 0, 0, 4]))
        time.sleep(0.05)
        fcntl.ioctl(fd, SET_TONE, TONE_ON if high else TONE_OFF)
        time.sleep(0.3)
        for offset in map(float, offsets.split(",")):
            for _ in range(int(rounds)):
                took, locked, found = search(fd, system, if_khz + round(offset * 1000), ksym)
                where = f"carrier at {offset * 1000 + found:+6.0f} kHz" if locked else "-"
                print(f"{mhz} {pol} {system} {ksym}  asked {offset:+5.1f} MHz  {took:6.2f} s  {'LOCK' if locked else 'none'}  {where}", flush=True)
    finally:
        fcntl.ioctl(fd, SET_TONE, TONE_OFF)
        fcntl.ioctl(fd, SET_VOLTAGE, VOLT_OFF)
        os.close(fd)
    return 0


signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # the LNB power goes off on this way out too
if len(sys.argv) > 1 and sys.argv[1] == "dead":
    sys.exit(dead("--limit" in sys.argv))
if len(sys.argv) >= 7 and sys.argv[1] == "lock":
    sys.exit(lock(*sys.argv[2:]))
sys.exit(__doc__)
