# Runs before code.py. This board has no WiFi radio, so art_engine.py
# can't NTP-sync a clock itself -- usb_time_sync.py (on the Mac) pushes
# the current time down a second, dedicated USB CDC serial port instead.
#
# That port has to be opened here, in boot.py -- usb_cdc's port
# configuration is fixed at USB enumeration time, before code.py ever
# runs. Keeping it separate from the console/REPL port means the device's
# own print() debug output can never land in the middle of a time-sync
# message and corrupt it (and vice versa).

import usb_cdc

usb_cdc.enable(console=True, data=True)
