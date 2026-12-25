# Pico Inky Art Engine

A small e-paper picture that draws itself a new artwork every minute.

![Black and white patterns changing on a small e-paper panel: a star, looping curves, cells, and rings](images/art.gif)

It runs on a Raspberry Pi Pico with a Pimoroni Inky Pack pressed onto it. The Pico makes up each picture from scratch, so there is no Wi-Fi, no account and no image library. Between 10 at night and 8 in the morning it can rest and hold the last picture.

> The pictures on this page were made on a computer by running this project's own drawing code, with the same 296 × 128 dots the panel has. The refresh flash in the animation is simulated, and a one-minute wait is cut to two seconds.

## Six kinds of picture

![Eighteen sample pictures, three of each kind, hung in rows](images/gallery.png)

| | Kind | What it draws |
|---|---|---|
| ![](images/superformula_stars.png) | **Superformula stars** | One shape at the center, from nearly a circle to a spiky star, with 2 to 11 points |
| ![](images/voronoi_angles.png) | **Voronoi angles** | Cracked-glass cells around 5 to 16 scattered points |
| ![](images/vector_grid_arcs.png) | **Vector grid** | An even grid of rings or crosses |
| ![](images/radial_symmetry_attractor.png) | **Radial attractor** | 60,000 steps of a looping equation, repeated around the center 3 to 6 times |
| ![](images/domain_warp_blobs.png) | **Blobs** | Soft rounded squares, shifted each time |
| ![](images/multi_layer_composition.png) | **Layers** | A star on top of a grid |

The radial attractor is a gamble. Some rolls fill the panel with loops, but in a test of 160 about two in three settled into a few dots on black. Press **A** to roll again.

## What you need

| Part | Notes |
|---|---|
| [Raspberry Pi Pico](https://www.raspberrypi.com/products/raspberry-pi-pico/) with headers | The plain one is fine |
| [Pimoroni Pico Inky Pack](https://shop.pimoroni.com/products/pico-inky-pack) | 2.9 inch black and white e-paper, 296 × 128, three buttons |
| Micro USB data cable | Some cables only charge |

No soldering if your Pico already has its headers. Line up the USB end with the marking on the Inky Pack and press the two together.

## Put it on your Pico

1. **Install CircuitPython.** Hold the BOOTSEL button while you plug the Pico in, then drag the [CircuitPython file for the Pico](https://circuitpython.org/board/raspberry_pi_pico/) onto the drive that appears. The Pico restarts as a drive named `CIRCUITPY`.
2. **Add one library.** Download the [CircuitPython library bundle](https://circuitpython.org/libraries) that matches your version, and copy `adafruit_framebuf.mpy` into the `lib` folder on `CIRCUITPY`.
3. **Copy three files from this project:**

   | Copy this | To this name on `CIRCUITPY` |
   |---|---|
   | `pico_inky.py` | `pico_inky.py` |
   | `boot.py` | `boot.py` |
   | `art_engine.py` | `code.py` |

4. **Unplug it and plug it back in.** The first picture takes 20 to 30 seconds.

After that it runs from any USB power supply.

## The buttons

| Button | What it does |
|---|---|
| **A** | Draws a new picture of the same kind |
| **B** | Moves to the next kind |
| **C** | Turns the dot shading on or off |

It stays with one kind until you press **B**. Shading only changes the radial attractor, because the other kinds are pure black and white:

![The same attractor with shading, where the thin areas look grey, and without, where they vanish](images/button-c.png)

## Try it without a Pico

This runs the real drawing code and saves the results as pictures:

```bash
pip install pillow
```

```bash
python3 tools/preview.py --count 12
```

Look in the new `preview` folder. Add `--seed 7` to get the same set every time.

## Letting it sleep at night (optional)

The Pico has no Wi-Fi and forgets the time when it loses power. On its own it draws day and night. If it stays plugged into a Mac, a small helper can tell it the time every five minutes, and it will rest from 10 pm to 8 am.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python3 usb_time_sync.py
```

To have it start whenever you log in, run `deploy/install.sh`. `deploy/uninstall.sh` removes it.

<details>
<summary>If the helper won't start from an external drive</summary>

macOS blocks background programs from reading external drives. Either keep this folder on the internal disk, or open System Settings, Privacy & Security, Full Disk Access, and add the Python that `readlink -f .venv/bin/python3` prints. Logs are in `~/Library/Logs/com.deskcompanion.usbtimesync/`.

</details>

## Change the settings

These are near the top of `art_engine.py`:

| Setting | Starts as | Meaning |
|---|---|---|
| `ACTIVE_INTERVAL_SECONDS` | `60` | Seconds between pictures |
| `ACTIVE_START_HOUR`, `ACTIVE_END_HOUR` | `8`, `22` | Waking hours, used only when it knows the time |
| `TZ_OFFSET_HOURS` | `-6` | Your offset from UTC. `-6` is Mountain Daylight Time. It doesn't adjust for daylight saving |

## How it works

Drawing in plain Python on a Pico is slow. A star takes 10 to 17 seconds to work out, 7 to convert to dots, and 3.3 for the panel to refresh, all measured on the real thing. So the engine works out the next picture while you're looking at the current one.

`pico_inky.py` talks to the panel directly. The standard CircuitPython driver came back before the refresh had finished and left part of this screen stuck. The notes at the top of that file explain the fix, which may help if your Inky Pack does the same.

| Pin | Used for |
|---|---|
| GP12, GP13, GP14 | Buttons A, B, C |
| GP17, GP18, GP19 | Panel select, clock, data |
| GP20, GP21, GP26 | Panel data/command, reset, busy |

## Files

| File | |
|---|---|
| `art_engine.py` | The six drawing functions, buttons and schedule |
| `pico_inky.py` | The panel driver |
| `boot.py` | Opens a second USB channel for the clock helper |
| `usb_time_sync.py`, `deploy/` | The optional clock helper for a Mac |
| `tools/preview.py` | Draws the art on your computer |
| `tools/make_images.py` | Rebuilds the pictures on this page |

MIT license. More projects at [enricolorenzo.com](https://enricolorenzo.com), and paintings at [enricotrujillo.com](https://enricotrujillo.com).
