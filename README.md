# Pico Inky Art Engine

Standalone generative-art piece for a Pimoroni Pico Inky Pack (296x128
UC8151D e-paper), running on the Raspberry Pi Pico that used to be
screenhub's `pico_inky_usb` fleet device. Not part of screenhub or the
DeskCompanion relay anymore -- no shared state, nothing else depends on
it running.

Six primitives (superformula stars, Voronoi cells, grid/arc lattices, a
folded chaotic attractor, domain-warped blobs, and a layered composite),
each regenerated with fresh random parameters, Bayer-dithered onto the
panel.

## Files

- `art_engine.py` -- the engine. Deploy as the device's `code.py`.
- `pico_inky.py` -- raw SPI driver for the panel (bypasses
  displayio/adafruit_uc8151d; see its own header for why).
- `boot.py` -- opens the second USB CDC port used for time sync.
- `usb_time_sync.py` -- runs on the Mac, *not* the device.

## Why there's a host-side script at all

This particular Pico has no WiFi radio, so it can't NTP-sync a clock
itself -- but the art engine's active-hours schedule (updates every
1 min from 8am-10pm, fully paused overnight) needs to know the time of
day. `usb_time_sync.py` pushes the current UTC epoch down the USB
connection every 5 minutes; `art_engine.py` applies it to the RTC. If
that script isn't running, or the device is plugged into some other
machine, the engine falls back to always-active fixed-interval updates
rather than refusing to run.

## Deploy to the device

```
cp pico_inky.py boot.py /Volumes/CIRCUITPY/
cp art_engine.py /Volumes/CIRCUITPY/code.py
```

Console output (prints, tracebacks) and the time-sync protocol are on
separate USB CDC ports (`boot.py` enables both). To watch the console:
find it with `serial.tools.list_ports` (VID 9114, product "Pico" --
two ports share that identity once both are enabled; the *lower*
`/dev/cu.usbmodem*` number is the console, the higher one is data,
confirmed empirically) and read it at 115200 baud.

## Run the time sync on the Mac (one-time)

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
deploy/install.sh    # launchd LaunchAgent, starts at login, restarts on crash
```

`deploy/uninstall.sh` to remove it. Logs land in
`~/Library/Logs/com.deskcompanion.usbtimesync/` -- **not** next to this
file, deliberately: this repo lives on the external `/Volumes/Blue` USB
drive, and launchd opens log paths itself before exec'ing the child, with
no TCC grant for that volume (same issue hit and documented in
`../../Waveshare/DeskCompanion/relay/README.md`). The venv's actual
python3 interpreter (`readlink -f .venv/bin/python3` -- not the symlink)
needs Full Disk Access in System Settings for the same reason; if you've
already granted it to the relay's interpreter and they resolve to the
same path (likely, if both venvs were made with the same system Python),
nothing further to do here.

## Buttons (on the device)

- **A**: randomize (regenerate the current primitive with new params)
- **B**: cycle to the next primitive
- **C**: toggle Bayer dithering vs. hard threshold (redraws only, no
  regeneration, doesn't reset the auto-update clock)

## Performance

No numpy, pure-Python pixel loops on an RP2040 -- measured on real
hardware, not estimated: `SUPERFORMULA_STARS` took gen=10-17s,
render=7s, refresh=3.3s for its first two cycles. `VORONOI_ANGLES` and
`RADIAL_SYMMETRY_ATTRACTOR` are the slow primitives (visible in serial
output as `gen=` times). The engine hides most of this by precomputing
the *next* frame during the idle gap after showing the current one, so
the 1-minute active-hours cadence isn't paying the generation cost right
at the update deadline -- see `art_engine.py`'s header comment for how.

---
More projects at [enricolorenzo.com](https://enricolorenzo.com) · art at [enricotrujillo.com](https://enricotrujillo.com)
