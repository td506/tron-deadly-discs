"""Right stick -> TRON throw keys, one clean keypad press per flick.

jzIntv's own stick handling never releases a direction when the stick slides into the next one, so
keypad keys pile up (and 1 and 9 together pause the game).  This reads the Xbox controller's right
stick through XInput and presses the keyboard keys 1-9 instead, which jzIntv takes as the right
keypad.  A key goes down when the stick leaves the center, stays the same key until the stick
returns, and then goes up.

    py tools/right_stick.py <jzIntv's process id>

Keys are only sent while that jzIntv has the keyboard, and this ends when jzIntv does.
tron_build.run() and trace_session.py start it.
"""
import ctypes
import ctypes.wintypes as W
import math
import sys
import time

PUSH = 0.60             # How far from the center counts as a throw: 1 is all the way.
RELEASE = 0.30          # Closer than this, the stick is back and the key goes up.
POLL = 0.004            # Seconds between looks at the stick.
STICK_MAX = 32767       # What XInput gives for a stick pushed all the way.
CONTROLLERS = 4         # As many as XInput can have.

SECTOR = 45             # Degrees for each of the eight directions.
SECTOR_KEYS = ["6", "3", "2", "1", "4", "7", "8", "9"]  # Counterclockwise, from the right.
SCAN_CODES = {str(digit): digit + 1 for digit in range(1, 10)}  # The row above the letters.

# For the Windows calls below.
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x0002, 0x0008
SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0
ERROR_SUCCESS = 0


class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [("wButtons", W.WORD), ("bLeftTrigger", W.BYTE), ("bRightTrigger", W.BYTE),
                ("sThumbLX", W.SHORT), ("sThumbLY", W.SHORT),
                ("sThumbRX", W.SHORT), ("sThumbRY", W.SHORT)]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", W.DWORD), ("Gamepad", XINPUT_GAMEPAD)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", W.WORD), ("wScan", W.WORD), ("dwFlags", W.DWORD),
                ("time", W.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class Content(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("largest", ctypes.c_byte * 32)]    # As big as the mouse's.
    _anonymous_ = ("content",)
    _fields_ = [("type", W.DWORD), ("content", Content)]


user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
xinput = ctypes.windll.xinput1_4


def send_key(key, up):
    """Press a key, "1" to "9", or let it go if up is true."""
    event = INPUT(type=INPUT_KEYBOARD)
    event.ki = KEYBDINPUT(wScan=SCAN_CODES[key],
                          dwFlags=KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0))
    user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event))


def focused_process():
    """The id of the process whose window has the keyboard."""
    process_id = W.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(process_id))
    return process_id.value


def read_pad():
    """The first controller's XINPUT_GAMEPAD, or None."""
    state = XINPUT_STATE()
    for number in range(CONTROLLERS):
        if xinput.XInputGetState(number, ctypes.byref(state)) == ERROR_SUCCESS:
            return state.Gamepad
    return None


def read_stick():
    """The right stick as (x, y), each from -1 to 1 with y up, or None without a controller."""
    pad = read_pad()
    return (pad.sThumbRX / STICK_MAX, pad.sThumbRY / STICK_MAX) if pad else None


def throw_key(x, y):
    """The key for the direction the stick is pushed in."""
    angle = math.degrees(math.atan2(y, x)) % 360
    return SECTOR_KEYS[int((angle + SECTOR / 2) // SECTOR) % len(SECTOR_KEYS)]


def controller_connected():
    return read_stick() is not None


def main(process_id):
    """Turn flicks into key presses until the process with this id ends."""
    process = kernel32.OpenProcess(SYNCHRONIZE, False, process_id)
    if not process:
        return              # It already ended.
    held_key = None
    try:
        while kernel32.WaitForSingleObject(process, 0) != WAIT_OBJECT_0:    # While it runs.
            # Without the keyboard the stick counts as centered, so a held key is let go.
            stick = read_stick() if focused_process() == process_id else None
            x, y = stick or (0, 0)
            distance = math.hypot(x, y)
            if held_key and distance < RELEASE:
                send_key(held_key, up=True)
                held_key = None
            elif not held_key and distance > PUSH:
                held_key = throw_key(x, y)
                send_key(held_key, up=False)
            time.sleep(POLL)
    finally:
        if held_key:
            send_key(held_key, up=True)


if __name__ == "__main__":
    main(int(sys.argv[1]))
