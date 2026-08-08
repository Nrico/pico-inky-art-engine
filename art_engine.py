# Multi-Primitive Art Engine for the Pico Inky Pack.
#
# Standalone generative-art piece -- port of a browser canvas prototype
# (296x128 <canvas>, same resolution as this panel, so no scaling). Not
# part of screenhub or the DeskCompanion relay -- no shared state, no
# device registry, nothing else on the network depends on this running.
#
# This particular board has no WiFi radio (see boot.py) -- it's the Pico
# that used to run screenhub's pico_inky_usb agent, wired to the Mac over
# USB, repurposed here to run standalone instead. Since it can't NTP-sync
# a clock itself but the schedule below needs to know the time of day, a
# companion script on the Mac (usb_time_sync.py) pushes the current UTC
# epoch down the same USB serial connection every few minutes. If that
# script isn't running -- or the device is plugged into something other
# than the Mac it's paired with -- this falls back to always-active,
# fixed-interval updates and keeps going.
#
#   Button A (GP12) = randomize (regenerate current primitive, new params)
#   Button B (GP13) = cycle to the next primitive
#   Button C (GP14) = toggle Bayer dithering vs. hard threshold (re-renders
#                      the existing buffer, no regeneration, doesn't
#                      restart the auto-update clock)
#
# Schedule: ACTIVE_START_HOUR-ACTIVE_END_HOUR updates every
# ACTIVE_INTERVAL_SECONDS; outside that window it's fully paused (no
# regeneration, no refresh -- the panel just holds whatever it last
# showed). Manual button presses always work regardless of the schedule.
#
# Precompute during downtime: a full generate+render+refresh cycle can
# take much longer than ACTIVE_INTERVAL_SECONDS on an RP2040 (no numpy,
# pure-Python pixel loops -- VORONOI_ANGLES and RADIAL_SYMMETRY_ATTRACTOR
# are the slow ones). Rather than pay that cost right at the update
# deadline, the *next* frame is generated into `pending_buf` immediately
# after showing the current one, using whatever time is left before the
# deadline is otherwise idle. When the deadline arrives, showing it is
# just a render+refresh (~3-4s) instead of gen+render+refresh -- the slow
# part already happened during the "downtime". If generation overruns the
# interval anyway, the update just lands late rather than on the dot.
#
# Color convention note: the source rendered the *generated* shape/curve
# pixels near-white (0xE8) against a near-black (0x15) background -- a
# "bright linework on a dark void" look, not the usual "dark ink on white
# paper". This port keeps that inversion: PicoInky's `pixel(x, y, 1)` is
# black ink, so a buffer value that's "lit" in the original sense is
# written as 0 (paper/white) here, and everything else as 1 (black). Most
# of the panel ends up inked black, with the primitive's curve traced out
# in white.

import gc
import time
import math
import random
import board
import digitalio
import usb_cdc
import rtc
from pico_inky import PicoInky

WIDTH = 296
HEIGHT = 128

# Time sync protocol (see usb_time_sync.py for the host side): MAGIC + 4
# bytes big-endian uint32 UTC epoch, over usb_cdc.data (the console/REPL
# port stays free for print() debug output, same separation
# screenhub's pico_inky_usb agent used this port for originally).
TIME_MAGIC = b"CLCK"

# Mountain Daylight Time (UTC-6). Switch to -7 for MST once DST ends.
TZ_OFFSET_HOURS = -6

ACTIVE_START_HOUR = 8   # 8am
ACTIVE_END_HOUR = 22    # 10pm -- window is [8, 22), so paused 22:00-7:59
ACTIVE_INTERVAL_SECONDS = 60

PRIMITIVES = [
    "SUPERFORMULA_STARS",
    "VORONOI_ANGLES",
    "VECTOR_GRID_ARCS",
    "RADIAL_SYMMETRY_ATTRACTOR",
    "DOMAIN_WARP_BLOBS",
    "MULTI_LAYER_COMPOSITION",
]

BAYER_4X4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)

# One byte per pixel (0-255), standing in for the browser version's
# Float32 buffer -- keeps this to ~37KB instead of ~148KB, which matters
# on an RP2040. "1.0" in the original becomes 255 here; the attractor's
# "+= 0.2" accumulation becomes "+= 51" (255/5), clamped at 255.
ON = 255
ACCUM_STEP = 51


def make_buffer():
    return bytearray(WIDTH * HEIGHT)


def generate_superformula(buf):
    for i in range(len(buf)):
        buf[i] = 0

    m = random.randint(2, 11)
    n1 = random.random() * 5 + 0.5
    n2 = random.random() * 5 + 0.5
    n3 = random.random() * 5 + 0.5

    cx = WIDTH / 2
    cy = HEIGHT / 2
    max_radius = min(WIDTH, HEIGHT) * 0.45
    two_pi = math.pi * 2

    angle = 0.0
    while angle < two_pi:
        t1 = abs(math.cos(m * angle / 4))
        t2 = abs(math.sin(m * angle / 4))
        s = t1 ** n2 + t2 ** n3
        r = s ** (-1 / n1) if s > 1e-9 else 0.0

        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        r_max = r * max_radius

        rad = 0.0
        while rad <= r_max:
            px = int(cx + cos_a * rad)
            py = int(cy + sin_a * rad)
            if 0 <= px < WIDTH and 0 <= py < HEIGHT:
                buf[py * WIDTH + px] = ON
            rad += 0.5
        angle += 0.005


def generate_voronoi(buf):
    for i in range(len(buf)):
        buf[i] = 0

    num_points = random.randint(5, 16)
    points = [(random.random() * WIDTH, random.random() * HEIGHT) for _ in range(num_points)]

    for y in range(HEIGHT):
        row = y * WIDTH
        for x in range(WIDTH):
            d1_sq = None
            d2_sq = None
            for (pxp, pyp) in points:
                dx = x - pxp
                dy = y - pyp
                dist_sq = dx * dx + dy * dy
                if d1_sq is None or dist_sq < d1_sq:
                    d2_sq = d1_sq
                    d1_sq = dist_sq
                elif d2_sq is None or dist_sq < d2_sq:
                    d2_sq = dist_sq

            d1 = math.sqrt(d1_sq)
            d2 = math.sqrt(d2_sq) if d2_sq is not None else d1
            buf[row + x] = ON if (d2 - d1) < 1.5 else 0


def generate_grid_arcs(buf):
    for i in range(len(buf)):
        buf[i] = 0

    spacing = random.randint(12, 27)
    draw_style = random.random() > 0.5

    y = spacing / 2
    while y < HEIGHT:
        x = spacing / 2
        while x < WIDTH:
            radius = spacing * 0.4
            if draw_style:
                # Intersecting diagonals through the cell center.
                i = -radius
                while i <= radius:
                    px = int(x + i)
                    py1 = int(y + i)
                    py2 = int(y - i)
                    if 0 <= px < WIDTH:
                        if 0 <= py1 < HEIGHT:
                            buf[py1 * WIDTH + px] = ON
                        if 0 <= py2 < HEIGHT:
                            buf[py2 * WIDTH + px] = ON
                    i += 1
            else:
                # A ring.
                a = 0.0
                while a < math.pi * 2:
                    px = int(x + math.cos(a) * radius)
                    py = int(y + math.sin(a) * radius)
                    if 0 <= px < WIDTH and 0 <= py < HEIGHT:
                        buf[py * WIDTH + px] = ON
                    a += 0.1
            x += spacing
        y += spacing


def generate_radial_attractor(buf):
    for i in range(len(buf)):
        buf[i] = 0

    a = random.random() * 4.0 - 2.0
    b = random.random() * 4.0 - 2.0
    c = random.random() * 4.0 - 2.0
    d = random.random() * 4.0 - 2.0
    folds = random.randint(3, 6)

    x, y = 0.1, 0.1
    scale_x = WIDTH / 6.0
    scale_y = HEIGHT / 6.0
    cx = WIDTH / 2
    cy = HEIGHT / 2
    fold_step = math.pi * 2 / folds

    for _ in range(60000):
        xx = math.sin(a * y) + c * math.cos(a * x)
        yy = math.sin(b * x) + d * math.cos(b * y)
        x, y = xx, yy

        base_angle = math.atan2(y, x)
        base_dist = math.hypot(x, y)

        for f in range(folds):
            sym_angle = base_angle + f * fold_step
            px = int(cx + math.cos(sym_angle) * base_dist * scale_x)
            py = int(cy + math.sin(sym_angle) * base_dist * scale_y)
            if 0 <= px < WIDTH and 0 <= py < HEIGHT:
                idx = py * WIDTH + px
                v = buf[idx] + ACCUM_STEP
                buf[idx] = v if v < 255 else 255


def generate_blobs(buf):
    seed = random.random() * 1000
    for y in range(HEIGHT):
        row = y * WIDTH
        for x in range(WIDTH):
            val = math.sin(x * 0.05 + seed) * math.cos(y * 0.05 + seed)
            buf[row + x] = ON if val > 0.2 else 0


def generate_multi_layer(buf):
    b1 = make_buffer()
    b2 = make_buffer()
    generate_grid_arcs(b1)
    generate_superformula(b2)
    for i in range(len(buf)):
        v = b1[i] + b2[i]
        buf[i] = v if v < 255 else 255


GENERATORS = {
    "SUPERFORMULA_STARS": generate_superformula,
    "VORONOI_ANGLES": generate_voronoi,
    "VECTOR_GRID_ARCS": generate_grid_arcs,
    "RADIAL_SYMMETRY_ATTRACTOR": generate_radial_attractor,
    "DOMAIN_WARP_BLOBS": generate_blobs,
    "MULTI_LAYER_COMPOSITION": generate_multi_layer,
}


def render(display, buf, dither):
    """Threshold buf into the panel's 1-bit framebuffer (see the color
    convention note at the top of this file for why 'lit' -> 0)."""
    for y in range(HEIGHT):
        row = y * WIDTH
        bayer_row = BAYER_4X4[y % 4]
        for x in range(WIDTH):
            val = buf[row + x]
            threshold = (bayer_row[x % 4] * 255 // 16) if dither else 127
            display.pixel(x, y, 0 if val > threshold else 1)


class Buttons:
    def __init__(self):
        self.pins = []
        for pin in (board.GP12, board.GP13, board.GP14):
            b = digitalio.DigitalInOut(pin)
            b.direction = digitalio.Direction.INPUT
            b.pull = digitalio.Pull.UP
            self.pins.append(b)

    def pressed(self):
        """Non-blocking: return index 0/1/2 of a newly-pressed button, or None."""
        for i, p in enumerate(self.pins):
            if not p.value:
                time.sleep(0.03)  # debounce confirm
                if not p.value:
                    while not p.value:
                        time.sleep(0.02)  # wait for release
                    return i
        return None


def apply_time(epoch_utc):
    rtc.RTC().datetime = time.localtime(epoch_utc + TZ_OFFSET_HOURS * 3600)
    print(f"Clock synced from host: {time.localtime()}")


def poll_time_sync(data_port, rx_buf):
    """Non-blocking: check usb_cdc.data for a TIME_MAGIC + 4-byte epoch
    message from usb_time_sync.py, applying it if a full one has arrived.
    rx_buf persists byte fragments across calls (host writes can land in
    more than one USB packet). Returns True if a message was applied."""
    n = data_port.in_waiting
    if n:
        rx_buf.extend(data_port.read(n))

    idx = rx_buf.find(TIME_MAGIC)
    if idx == -1:
        # No magic yet -- keep the tail in case it's a split match, drop the rest.
        # (Slice assignment, not `del rx_buf[:n]` -- this CircuitPython build's
        # bytearray doesn't support slice deletion, only slice assignment.)
        if len(rx_buf) > len(TIME_MAGIC):
            rx_buf[:] = rx_buf[-len(TIME_MAGIC):]
        return False

    rx_buf[:idx] = b""  # drop anything before the magic (a previous partial/garbled message)
    if len(rx_buf) < len(TIME_MAGIC) + 4:
        return False  # magic seen, payload still in flight -- wait for the rest

    epoch = int.from_bytes(rx_buf[len(TIME_MAGIC):len(TIME_MAGIC) + 4], "big")
    rx_buf[:len(TIME_MAGIC) + 4] = b""
    apply_time(epoch)
    try:
        data_port.write(b"K")
    except Exception:
        pass
    return True


def is_active_now():
    hour = time.localtime().tm_hour
    return ACTIVE_START_HOUR <= hour < ACTIVE_END_HOUR


def main():
    display = PicoInky()
    buttons = Buttons()

    buf = make_buffer()
    mode_idx = 0
    dither = True

    time_port = None
    time_rx_buf = bytearray()
    have_clock = False
    try:
        time_port = usb_cdc.data
        time_port.timeout = 0  # non-blocking reads
        print("Listening for time sync on usb_cdc.data...")
    except Exception as e:
        print("usb_cdc.data unavailable (%s) -- no schedule, always active at %ds"
              % (e, ACTIVE_INTERVAL_SECONDS))

    def generate(buffer, name):
        print(f"Generating {name}...")
        t0 = time.monotonic()
        GENERATORS[name](buffer)
        print(f"  gen={time.monotonic() - t0:.1f}s")
        gc.collect()  # multi-layer allocates two extra 37KB buffers -- release promptly

    def show(name):
        t0 = time.monotonic()
        render(display, buf, dither)
        render_time = time.monotonic() - t0
        refresh_time = display.show()
        print(f"{name}: render={render_time:.1f}s refresh={refresh_time:.1f}s dither={dither}")

    # First frame, always shown regardless of schedule.
    generate(buf, PRIMITIVES[mode_idx])
    show(PRIMITIVES[mode_idx])
    last_update = time.monotonic()

    pending_buf = None  # next frame, precomputed during the idle gap before it's due

    while True:
        choice = buttons.pressed()
        if choice == 0:  # A: randomize current primitive, right now
            pending_buf = None
            generate(buf, PRIMITIVES[mode_idx])
            show(PRIMITIVES[mode_idx])
            last_update = time.monotonic()
            continue
        elif choice == 1:  # B: cycle to the next primitive, right now
            pending_buf = None
            mode_idx = (mode_idx + 1) % len(PRIMITIVES)
            generate(buf, PRIMITIVES[mode_idx])
            show(PRIMITIVES[mode_idx])
            last_update = time.monotonic()
            continue
        elif choice == 2:  # C: toggle dithering -- re-render only, timer untouched
            dither = not dither
            show(PRIMITIVES[mode_idx])
            continue

        # usb_time_sync.py on the host pushes a fresh epoch every few
        # minutes on its own schedule -- just apply whatever arrives.
        if time_port is not None:
            try:
                if poll_time_sync(time_port, time_rx_buf):
                    have_clock = True
            except Exception as e:
                print(f"Time sync read failed: {e}")

        active = is_active_now() if have_clock else True
        if not active:
            pending_buf = None  # don't bother precomputing into a paused window
            time.sleep(0.5)
            continue

        elapsed = time.monotonic() - last_update
        if elapsed < ACTIVE_INTERVAL_SECONDS and pending_buf is None:
            # Downtime: the panel isn't due for an update yet, so generate
            # the next frame now instead of waiting for the deadline.
            pending_buf = make_buffer()
            generate(pending_buf, PRIMITIVES[mode_idx])

        if elapsed >= ACTIVE_INTERVAL_SECONDS:
            if pending_buf is not None:
                buf = pending_buf
                pending_buf = None
            else:
                # Generation overran the interval -- nothing precomputed yet, do it inline.
                generate(buf, PRIMITIVES[mode_idx])
            show(PRIMITIVES[mode_idx])
            last_update = time.monotonic()

        time.sleep(0.05)


main()
