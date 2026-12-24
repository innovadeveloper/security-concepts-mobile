#!/usr/bin/env python3
"""Muestra CPU de proceso y PSS para un intervalo elegido manualmente en F09."""

import argparse
import re
import subprocess
import time

PACKAGE = "dev.runtimeintegritylab.runtime_integrity_lab"


def adb(*args):
    return subprocess.check_output(["adb", "-s", "emulator-5554", *args], text=True).strip()


def ticks(pid):
    stat = adb("shell", "cat", f"/proc/{pid}/stat")
    fields = stat.rsplit(")", 1)[1].split()
    return int(fields[11]) + int(fields[12])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("interval", choices=("off", "1s", "5s", "15s"))
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("--seconds debe ser positivo")
    pid = adb("shell", "pidof", PACKAGE)
    hz = int(adb("shell", "getconf", "CLK_TCK"))
    start_ticks = ticks(pid)
    start = time.monotonic()
    time.sleep(args.seconds)
    end_ticks = ticks(pid)
    elapsed = time.monotonic() - start
    if adb("shell", "pidof", PACKAGE) != pid:
        raise RuntimeError("El proceso cambió durante la medición")
    memory = adb("shell", "dumpsys", "meminfo", PACKAGE)
    match = re.search(r"^\s*TOTAL PSS:\s*(\d+)", memory, re.MULTILINE)
    if not match:
        raise RuntimeError("No se encontró TOTAL PSS en dumpsys meminfo")
    cpu = 100 * (end_ticks - start_ticks) / hz / elapsed
    print(f"interval={args.interval} pid={pid} elapsed_s={elapsed:.2f} "
          f"cpu_ticks={end_ticks-start_ticks} hz={hz} cpu_one_core_pct={cpu:.2f} "
          f"pss_kb={match.group(1)}")


if __name__ == "__main__":
    main()
