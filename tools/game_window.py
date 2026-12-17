"""The full-screen game's window: fills the screen without a frame, with a close button on top.

jzIntv's own full screen leaves no room for other windows, so the launcher starts it in a window as
big as the screen and takes the frame off.
"""
import contextlib
import ctypes
import ctypes.wintypes as W
import tkinter as tk

from launcher_style import CYAN, DEEP, HOT_PINK, WHITE

user32 = ctypes.WinDLL("user32")
user32.GetWindowLongPtrW.restype = user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = W.HWND, ctypes.c_int
user32.SetWindowLongPtrW.argtypes = W.HWND, ctypes.c_int, ctypes.c_ssize_t
user32.SetWindowPos.argtypes = (W.HWND, W.HWND, *[ctypes.c_int] * 4, W.UINT)
user32.PostMessageW.argtypes = W.HWND, W.UINT, W.WPARAM, W.LPARAM
user32.GetAncestor.restype, user32.GetAncestor.argtypes = W.HWND, (W.HWND, W.UINT)
user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
user32.SetThreadDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
EACH_WINDOW = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)

STYLE, EXTRA_STYLE = -16, -20
FRAMELESS = 0x90000000          # WS_POPUP | WS_VISIBLE
NO_FOCUS = 0x08000088           # WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
CLOSE = 0x0010                  # WM_CLOSE
SIZE = 60, 74                   # Of the button; beside the picture on a 16:9 screen.


@contextlib.contextmanager
def real_pixels():
    """Sizes in the screen's own pixels, though Windows scales the launcher."""
    before = user32.SetThreadDpiAwarenessContext(-3)    # Per monitor aware.
    try:
        yield
    finally:
        user32.SetThreadDpiAwarenessContext(before)


def find(pid):
    """The visible jzIntv window of this process, or None."""
    found = []

    def look(window, _):
        owner, name = W.DWORD(), ctypes.create_unicode_buffer(64)
        user32.GetWindowThreadProcessId(W.HWND(window), ctypes.byref(owner))
        user32.GetClassNameW(W.HWND(window), name, 64)
        if owner.value == pid and name.value == "SDL_app" and user32.IsWindowVisible(W.HWND(window)):
            found.append(window)
        return True
    user32.EnumWindows(EACH_WINDOW(look), 0)
    return found[0] if found else None


def fill_screen(window, size):
    """Take the frame off a window, cover the screen with it and move the mouse out of the way."""
    with real_pixels():
        user32.SetWindowLongPtrW(window, STYLE, ctypes.c_int32(FRAMELESS).value)
        user32.SetWindowPos(window, None, 0, 0, *size, 0x0060)  # Frame changed, show it.
        user32.SetCursorPos(size[0] - 1, size[1] - 1)
    user32.SetForegroundWindow(W.HWND(window))


def close(window):
    user32.PostMessageW(window, CLOSE, 0, 0)


class CloseButton(tk.Toplevel):
    """A small button in the top right corner, for touch and mouse.  The game keeps the keyboard."""

    def __init__(self, parent, fonts, hint, command):
        super().__init__(parent, bg=CYAN)
        self.withdraw()
        self.overrideredirect(True)
        face = tk.Canvas(self, width=SIZE[0] - 2, height=SIZE[1] - 2, bg=DEEP, highlightthickness=0)
        face.pack(padx=1, pady=1)
        middle = SIZE[0] // 2 - 1
        for dx in (-9, 9):
            face.create_line(middle - dx, 10, middle + dx, 28, fill=HOT_PINK, width=4)
        face.create_text(middle, 42, text="CLOSE", font=fonts.small, fill=WHITE)
        face.create_text(middle, 59, text=hint, font=fonts.small, fill=CYAN)
        face.bind("<ButtonRelease-1>", lambda event: command())
        self.geometry(f"{SIZE[0]}x{SIZE[1]}+{self.winfo_screenwidth() - SIZE[0] - 2}+2")
        self.update_idletasks()
        frame = user32.GetAncestor(self.winfo_id(), 2)
        user32.SetWindowLongPtrW(frame, EXTRA_STYLE, NO_FOCUS)
        self.frame = frame

    def appear(self):
        self.deiconify()
        user32.SetWindowPos(self.frame, W.HWND(-1), 0, 0, 0, 0, 0x0013)  # On top, not activated.
