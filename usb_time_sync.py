"""
Runs on the Mac. Feeds wall-clock time to the Pico Inky art engine
(art_engine.py) over USB serial -- that board has no WiFi radio (it's the
Pico that used to run screenhub's pico_inky_usb agent; see art_engine.py's
header), so it can't NTP-sync a clock itself, but its active-hours
schedule (8am-10pm by default) needs to know the time of day. This is the
only thing this script does; unlike screenhub's usb_epaper_agent.py it
doesn't touch screenhub in any way -- this device is no longer part of
that fleet.

Wire protocol, over the Pico's *second* USB CDC serial port (opened by
boot.py via usb_cdc.enable(data=True), kept separate from the
console/REPL port so the device's own print() debug output can never
corrupt a sync message in flight):

    MAGIC (b"CLCK") + 4 bytes, big-endian uint32 Unix epoch (UTC).
    One ACK byte (b"K") comes back once the device has applied it.

Usage:
    python3 usb_time_sync.py
"""

import argparse
import time

import serial
import serial.tools.list_ports

MAGIC = b"CLCK"
ACK_TIMEOUT = 5  # seconds -- just a serial round trip, nothing slow involved

# This board's own USB descriptors (same identity screenhub's
# usb_epaper_agent.py looks for -- it's the same physical Pico, just
# running different firmware now).
PICO_VID = 9114
PICO_PRODUCT = "Pico"


def find_data_port(target_serial, explicit_port):
    """Returns (device path, USB serial number) for the Pico's *data*
    port -- duplicated from screenhub's usb_epaper_agent.py rather than
    imported, deliberately: this device isn't part of that fleet anymore
    and this script shouldn't depend on that codebase."""
    if explicit_port:
        ports = serial.tools.list_ports.comports()
        match = next((p for p in ports if p.device == explicit_port), None)
        return explicit_port, (match.serial_number if match else "unknown")

    def matches(p):
        if target_serial:
            return p.serial_number == target_serial
        return p.vid == PICO_VID and (p.product or "") == PICO_PRODUCT

    ports = serial.tools.list_ports.comports()
    candidates = [p for p in ports if matches(p)]

    if not candidates:
        raise RuntimeError(
            "No matching Pico serial port found. Candidates seen: "
            + ", ".join(f"{p.device} ({p.product}, serial={p.serial_number})" for p in ports)
            + ". Pass --serial or --port explicitly."
        )

    if len(candidates) == 1:
        p = candidates[0]
        return p.device, p.serial_number

    if len(candidates) == 2:
        # Both interfaces of one physical device report the same USB
        # serial number -- pyserial doesn't expose a usable interface
        # name on macOS to tell them apart directly. CircuitPython
        # registers console before data when both are enabled
        # (usb_cdc.enable(console=True, data=True)), which macOS
        # consistently enumerates as the *later* /dev/cu.usbmodem* path
        # (confirmed empirically in screenhub's usb_epaper_agent.py).
        ordered = sorted(candidates, key=lambda p: p.device)
        p = ordered[-1]
        return p.device, p.serial_number

    raise RuntimeError(
        "Expected 1 or 2 candidate ports for the Pico, found "
        f"{len(candidates)}: " + ", ".join(p.device for p in candidates)
        + ". Pass --serial or --port explicitly."
    )


def send_time(ser):
    epoch = int(time.time())  # Python's time.time() is already UTC epoch seconds
    msg = MAGIC + epoch.to_bytes(4, "big")
    ser.write(msg)
    ser.flush()
    ack = ser.read(1)
    if ack != b"K":
        raise TimeoutError(f"no ACK from device within {ACK_TIMEOUT}s (got {ack!r})")
    return epoch


def run(args):
    port, usb_serial = find_data_port(args.serial, args.port)
    print(f"usb_time_sync: port={port} serial={usb_serial} interval={args.interval}s")

    ser = serial.Serial(port, baudrate=115200, timeout=ACK_TIMEOUT)

    while True:
        try:
            if not ser.is_open:
                ser.open()
            epoch = send_time(ser)
            print(f"usb_time_sync: sent {epoch}, device ACKed ({time.ctime(epoch)})")
        except (serial.SerialException, TimeoutError) as e:
            print(f"usb_time_sync: serial error: {e}")
            try:
                ser.close()
            except Exception:
                pass
            try:
                ser.open()
            except Exception as reopen_err:
                print(f"usb_time_sync: reopen failed: {reopen_err}")
        except Exception as e:
            print(f"usb_time_sync: unexpected error: {e}")

        time.sleep(args.interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--interval", type=float, default=300.0, help="seconds between time-sync pushes (default: 5 min)")
    parser.add_argument("--serial", default=None, help="USB serial number of the target Pico (auto-detects if omitted and exactly one is present)")
    parser.add_argument("--port", default=None, help="explicit serial device path (e.g. /dev/cu.usbmodem11103), bypasses auto-detection entirely")
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
