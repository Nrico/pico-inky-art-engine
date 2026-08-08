# Raw CircuitPython driver for the Pimoroni Pico Inky Pack (UC8151D, 296x128).
#
# Bypasses displayio's EPaperDisplay/adafruit_uc8151d: on this board, its
# busy-pin handling returns from refresh() in ~0.5s instead of the real
# ~3.3s a full refresh takes, powering the panel off mid-waveform and
# leaving part of the screen permanently stuck.
#
# Also sends an explicit TRES (0x61) resolution command that Adafruit's
# official plain-B&W start sequence omits. Without it, this panel's factory
# default resolution setting didn't cover the full 128x296 area, so part of
# the screen was never scanned/updated no matter what was sent -- this was
# the actual root cause of the permanently stuck regions.
#
# Content is composed in landscape (296 wide x 128 tall, matching how the
# panel is physically mounted) via adafruit_framebuf, then remapped into
# the chip's native 128x296 portrait RAM layout before sending.

import time
import board
import busio
import digitalio
import displayio
import adafruit_framebuf

RAM_W = 128
RAM_H = 296
SCREEN_W = 296
SCREEN_H = 128


class PicoInky:
    def __init__(self):
        displayio.release_displays()

        self._cs = digitalio.DigitalInOut(board.GP17)
        self._cs.switch_to_output(value=True)
        self._dc = digitalio.DigitalInOut(board.GP20)
        self._dc.switch_to_output(value=False)
        self._rst = digitalio.DigitalInOut(board.GP21)
        self._rst.switch_to_output(value=True)
        self._busy = digitalio.DigitalInOut(board.GP26)
        self._busy.switch_to_input()

        self._spi = busio.SPI(board.GP18, board.GP19)
        while not self._spi.try_lock():
            pass
        self._spi.configure(baudrate=1_000_000, polarity=0, phase=0)
        self._spi.unlock()

        self._sbuf = bytearray(SCREEN_W * SCREEN_H // 8)
        self.buf = adafruit_framebuf.FrameBuffer(
            self._sbuf, SCREEN_W, SCREEN_H, adafruit_framebuf.MHMSB
        )

        self._init_panel()

    def _cmd(self, byte, data=b""):
        while not self._spi.try_lock():
            pass
        self._dc.value = False
        self._cs.value = False
        self._spi.write(bytes([byte]))
        self._cs.value = True
        if data:
            self._dc.value = True
            self._cs.value = False
            self._spi.write(data)
            self._cs.value = True
        self._spi.unlock()

    def _wait_busy(self, timeout=30):
        t0 = time.monotonic()
        while self._busy.value is False:
            if time.monotonic() - t0 > timeout:
                print("PicoInky: WARNING busy wait timed out")
                return
            time.sleep(0.02)

    def _init_panel(self):
        self._rst.value = False
        time.sleep(0.05)
        self._rst.value = True
        time.sleep(0.05)
        self._wait_busy()

        self._cmd(0x04)  # power on
        time.sleep(0.2)
        self._wait_busy()
        self._cmd(0x00, bytes([0x1F]))  # panel setting
        self._cmd(0x61, bytes([0x80, 0x01, 0x28]))  # TRES: 128 x 296 (the fix)
        self._cmd(0x50, bytes([0x97]))  # CDI / VCOM setting

    def fill(self, color):
        self.buf.fill(color)

    def text(self, s, x, y, color=1):
        self.buf.text(s, x, y, color)

    def rect(self, x, y, w, h, color=1):
        self.buf.rect(x, y, w, h, color)

    def fill_rect(self, x, y, w, h, color=1):
        self.buf.fill_rect(x, y, w, h, color)

    def hline(self, x, y, w, color=1):
        self.buf.hline(x, y, w, color)

    def pixel(self, x, y, color=1):
        self.buf.pixel(x, y, color)

    def show(self):
        """Remap the landscape buffer into native RAM layout and refresh."""
        native = bytearray(RAM_W * RAM_H // 8)
        nfb = adafruit_framebuf.FrameBuffer(native, RAM_W, RAM_H, adafruit_framebuf.MHMSB)
        for sx in range(SCREEN_W):
            for sy in range(SCREEN_H):
                if self.buf.pixel(sx, sy):
                    nfb.pixel(sy, RAM_H - 1 - sx, 1)

        # This panel renders bit=1 as white / bit=0 as black -- the opposite
        # of the 1=black convention we drew the buffer in -- so invert here.
        for i in range(len(native)):
            native[i] = (~native[i]) & 0xFF

        t0 = time.monotonic()
        self._cmd(0x13, bytes(native))  # write B/W RAM
        self._cmd(0x12)  # DRF: trigger refresh
        self._wait_busy(20)
        return time.monotonic() - t0
