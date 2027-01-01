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

# For the Windows calls below.
GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_POPUP, WS_VISIBLE = 0x80000000, 0x10000000
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x00000008, 0x00000080, 0x08000000
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
SWP_FRAMECHANGED, SWP_SHOWWINDOW = 0x0020, 0x0040
HWND_TOPMOST = -1
WM_CLOSE = 0x0010
GA_ROOT = 2
DPI_PER_MONITOR_AWARE = -3

BUTTON_WIDTH, BUTTON_HEIGHT = 60, 74    # It fits beside the picture on a 16:9 screen.


@contextlib.contextmanager
def real_pixels():
    """Sizes in the screen's own pixels, though Windows scales the launcher."""
    before = user32.SetThreadDpiAwarenessContext(DPI_PER_MONITOR_AWARE)
    try:
        yield
    finally:
        user32.SetThreadDpiAwarenessContext(before)


def find(process_id):
    """The visible jzIntv window of this process, or None."""
    found = []

    def look(window, _):
        handle = W.HWND(window)
        owner, class_name = W.DWORD(), ctypes.create_unicode_buffer(64)
        user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        user32.GetClassNameW(handle, class_name, len(class_name))
        if (owner.value == process_id and class_name.value == "SDL_app"
                and user32.IsWindowVisible(handle)):
            found.append(window)
        return True                     # Go on to the next window.
    user32.EnumWindows(EACH_WINDOW(look), 0)
    return found[0] if found else None


def fill_screen(window, size):
    """Take the frame off a window, cover the screen with it and move the mouse out of the way."""
    width, height = size
    frameless = ctypes.c_int32(WS_POPUP | WS_VISIBLE).value     # Windows wants it signed.
    with real_pixels():
        user32.SetWindowLongPtrW(window, GWL_STYLE, frameless)
        user32.SetWindowPos(window, None, 0, 0, width, height, SWP_FRAMECHANGED | SWP_SHOWWINDOW)
        user32.SetCursorPos(width - 1, height - 1)
    user32.SetForegroundWindow(W.HWND(window))


def close(window):
    """Ask the window to close, as its own close button would."""
    user32.PostMessageW(window, WM_CLOSE, 0, 0)


class CloseButton(tk.Toplevel):
    """A small button in the top right corner, for touch and mouse.  The game keeps the keyboard."""

    def __init__(self, parent, fonts, hint, command):
        """hint is a second line under CLOSE; command is called when it is clicked."""
        super().__init__(parent, bg=CYAN)       # This shows as a thin line round the face.
        self.withdraw()
        self.overrideredirect(True)
        face = tk.Canvas(self, width=BUTTON_WIDTH - 2, height=BUTTON_HEIGHT - 2, bg=DEEP,
                         highlightthickness=0)
        face.pack(padx=1, pady=1)
        middle = BUTTON_WIDTH // 2 - 1
        for slant in (-9, 9):           # The two strokes of an X.
            face.create_line(middle - slant, 10, middle + slant, 28, fill=HOT_PINK, width=4)
        face.create_text(middle, 42, text="CLOSE", font=fonts.small, fill=WHITE)
        face.create_text(middle, 59, text=hint, font=fonts.small, fill=CYAN)
        face.bind("<ButtonRelease-1>", lambda event: command())
        left = self.winfo_screenwidth() - BUTTON_WIDTH - 2
        self.geometry(f"{BUTTON_WIDTH}x{BUTTON_HEIGHT}+{left}+2")
        self.update_idletasks()
        self.frame = user32.GetAncestor(self.winfo_id(), GA_ROOT)
        user32.SetWindowLongPtrW(self.frame, GWL_EXSTYLE,
                                 WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST)

    def appear(self):
        """Show it above the game, without taking the keyboard."""
        self.deiconify()
        user32.SetWindowPos(self.frame, W.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
