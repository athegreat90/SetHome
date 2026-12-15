"""Minimal Windows control of the authorized Minecraft window: focus, screenshot, chat, keys, mouse.

Targets only the window whose title starts with "Minecraft". Usage:
  mcctl.py shot <png>          mcctl.py chat "<text or /command>"     mcctl.py key <name> [hold_ms]
  mcctl.py click <left|right> <hold_ms>     mcctl.py look <dx> <dy>     mcctl.py status
"""
import ctypes
import sys
import time
from ctypes import wintypes

import mss
import mss.tools

ctypes.windll.shcore.SetProcessDpiAwareness(2)  # real pixels on scaled displays
U = ctypes.windll.user32
VK = {"t": 0x54, "enter": 0x0D, "esc": 0x1B, "f2": 0x71, "q": 0x51, "e": 0x45, "w": 0x57, "a": 0x41,
      "s": 0x53, "d": 0x44, "space": 0x20, "shift": 0x10, **{str(i): 0x30 + i for i in range(10)}}


def find_window() -> int:
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        buf = ctypes.create_unicode_buffer(256)
        U.GetWindowTextW(hwnd, buf, 256)
        if U.IsWindowVisible(hwnd) and buf.value.startswith("Minecraft"):
            found.append(hwnd)
        return True

    U.EnumWindows(cb, 0)
    if len(found) != 1:
        sys.exit(f"expected exactly one Minecraft window, found {len(found)}")
    return found[0]


def focus(hwnd: int) -> None:
    U.keybd_event(0x12, 0, 0, 0)  # Alt unlocks SetForegroundWindow
    U.ShowWindow(hwnd, 9)
    U.SetForegroundWindow(hwnd)
    U.keybd_event(0x12, 0, 2, 0)
    time.sleep(0.4)
    if U.GetForegroundWindow() != hwnd:
        sys.exit("could not focus the Minecraft window")


class KI(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MI(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INP(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KI), ("mi", MI)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def send(inp: INP) -> None:
    U.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INP))


def key_event(vk=0, char=None, up=False) -> None:
    if char is not None:
        flags = 0x4 | (0x2 if up else 0)
        send(INP(1, ki=KI(0, ord(char), flags, 0, 0)))
    else:
        send(INP(1, ki=KI(vk, U.MapVirtualKeyW(vk, 0), 0x2 if up else 0, 0, 0)))


def press(name: str, hold_ms: int = 60) -> None:
    key_event(VK[name])
    time.sleep(hold_ms / 1000)
    key_event(VK[name], up=True)
    time.sleep(0.15)


def mouse(flags: int, dx=0, dy=0) -> None:
    send(INP(0, mi=MI(dx, dy, 0, flags, 0, 0)))


def shot(hwnd: int, path: str) -> None:
    rect, pt = wintypes.RECT(), wintypes.POINT(0, 0)
    U.GetClientRect(hwnd, ctypes.byref(rect))
    U.ClientToScreen(hwnd, ctypes.byref(pt))
    region = {"left": pt.x, "top": pt.y, "width": rect.right, "height": rect.bottom}
    with mss.MSS() as sct:
        mss.tools.to_png(*(lambda g: (g.rgb, g.size))(sct.grab(region)), output=path)
    print(path)


def run(cmd: str, args: list) -> None:
    hwnd = find_window()
    focus(hwnd)
    if cmd == "shot":
        shot(hwnd, args[0])
    elif cmd == "chat":
        press("t")
        time.sleep(0.3)
        for ch in args[0]:
            key_event(char=ch)
            key_event(char=ch, up=True)
            time.sleep(0.02)
        press("enter")
    elif cmd == "key":
        press(args[0], int(args[1]) if len(args) > 1 else 60)
    elif cmd == "click":
        down, up = (0x2, 0x4) if args[0] == "left" else (0x8, 0x10)
        mouse(down)
        time.sleep(int(args[1]) / 1000)
        mouse(up)
    elif cmd == "look":
        mouse(0x1, int(args[0]), int(args[1]))
    elif cmd == "status":
        print("ok", hwnd)
    else:
        raise ValueError(f"unknown command {cmd}")


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2:])
