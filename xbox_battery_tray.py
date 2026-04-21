"""
Xbox Controller Battery Indicator - System Tray (minimal)
---------------------------------------------------------
Pokazuje poziom baterii kontrolera Xbox jako ikonka w trayu.
Najedź myszą na ikonkę, aby zobaczyć nazwę kontrolera, procent
oraz szacowany czas pozostały.

Wymaga: Windows 10/11, kontroler Xbox (Bluetooth / bezprzewodowy / kablem).

Instalacja:
    pip install pystray pillow

Uruchomienie:
    pythonw xbox_battery_tray.py
"""

import ctypes
import ctypes.wintypes as wt
import sys
import os
import winreg
import threading

from PIL import Image, ImageDraw
import pystray

_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APP_NAME = "XboxBattery"


def _get_exe_path():
    if getattr(sys, "frozen", False):
        return sys.executable
    return os.path.abspath(__file__)


def is_autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, _APP_NAME)
            return True
    except FileNotFoundError:
        return False


def set_autostart(enable):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enable:
            winreg.SetValueEx(key, _APP_NAME, 0, winreg.REG_SZ, f'"{_get_exe_path()}"')
        else:
            try:
                winreg.DeleteValue(key, _APP_NAME)
            except FileNotFoundError:
                pass


# ---------------------------------------------------------------------------
# XInput — odczyt baterii z kontrolerów Xbox
# ---------------------------------------------------------------------------
_XINPUT_DLL_NAMES = ("XInput1_4.dll", "XInput1_3.dll", "XInput9_1_0.dll")

_xinput = None
for _name in _XINPUT_DLL_NAMES:
    try:
        _xinput = ctypes.WinDLL(_name)
        break
    except OSError:
        continue

if _xinput is None:
    raise RuntimeError("Nie znaleziono XInput DLL. Wymagany Windows.")


BATTERY_DEVTYPE_GAMEPAD = 0x00

BATTERY_TYPE_DISCONNECTED = 0x00
BATTERY_TYPE_WIRED        = 0x01
BATTERY_TYPE_ALKALINE     = 0x02
BATTERY_TYPE_NIMH         = 0x03
BATTERY_TYPE_UNKNOWN      = 0xFF

BATTERY_LEVEL_EMPTY  = 0x00
BATTERY_LEVEL_LOW    = 0x01
BATTERY_LEVEL_MEDIUM = 0x02
BATTERY_LEVEL_FULL   = 0x03

# Mapowanie 4 poziomów XInput na procenty
_LEVEL_TO_PERCENT = {
    BATTERY_LEVEL_EMPTY:  5,
    BATTERY_LEVEL_LOW:   25,
    BATTERY_LEVEL_MEDIUM: 60,
    BATTERY_LEVEL_FULL:  100,
}

# Szacowany pełny czas pracy Xbox pada w godzinach (dla nowych padów Xbox Series)
_FULL_BATTERY_HOURS = 40


class XINPUT_BATTERY_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BatteryType",  wt.BYTE),
        ("BatteryLevel", wt.BYTE),
    ]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [
        ("dwPacketNumber", wt.DWORD),
        ("Gamepad",        ctypes.c_byte * 12),
    ]


_XInputGetBatteryInformation = _xinput.XInputGetBatteryInformation
_XInputGetBatteryInformation.argtypes = [
    wt.DWORD, wt.BYTE, ctypes.POINTER(XINPUT_BATTERY_INFORMATION)
]
_XInputGetBatteryInformation.restype = wt.DWORD

_XInputGetState = _xinput.XInputGetState
_XInputGetState.argtypes = [wt.DWORD, ctypes.POINTER(XINPUT_STATE)]
_XInputGetState.restype  = wt.DWORD

ERROR_SUCCESS = 0


def read_controller_battery():
    """
    Zwraca (percent, wired, connected) dla pierwszego podłączonego kontrolera.
    """
    for user_index in range(4):
        state = XINPUT_STATE()
        if _XInputGetState(user_index, ctypes.byref(state)) != ERROR_SUCCESS:
            continue

        info = XINPUT_BATTERY_INFORMATION()
        result = _XInputGetBatteryInformation(
            user_index, BATTERY_DEVTYPE_GAMEPAD, ctypes.byref(info)
        )
        if result != ERROR_SUCCESS:
            continue

        btype = info.BatteryType & 0xFF
        blevel = info.BatteryLevel & 0xFF

        if btype == BATTERY_TYPE_DISCONNECTED:
            continue
        if btype == BATTERY_TYPE_WIRED:
            return (100, True, True)

        percent = _LEVEL_TO_PERCENT.get(blevel, 0)
        return (percent, False, True)

    return (None, False, False)


def format_remaining_time(percent):
    """Szacuje pozostały czas pracy na podstawie procentu."""
    if percent is None or percent <= 0:
        return "—"
    hours = _FULL_BATTERY_HOURS * (percent / 100)
    if hours >= 1:
        h = int(hours)
        m = int((hours - h) * 60)
        if m == 0:
            return f"~{h} h"
        return f"~{h} h {m} min"
    minutes = int(hours * 60)
    return f"~{minutes} min"


# ---------------------------------------------------------------------------
# Ikona baterii — ładniejsza, większa, z zaokrąglonymi rogami i błyskiem
# ---------------------------------------------------------------------------
def _rounded_rect(draw, box, radius, fill=None, outline=None, width=1):
    """Prostokąt z zaokrąglonymi rogami (Pillow >=8.2)."""
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def make_tray_icon(percent):
    """Rysuje ikonę baterii 128x128, cała bateria w jednym kolorze."""
    size = 128
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Pozioma bateria, wyśrodkowana — duża, wypełnia ikonę
    body_left, body_top, body_right, body_bottom = 4, 22, 114, 106
    tip_left, tip_top, tip_right, tip_bottom = 114, 44, 124, 84
    corner_radius = 12
    tip_radius = 4

    # Jeden mocny kolor dla całej baterii w zależności od poziomu
    if percent is None:
        color = (150, 150, 150, 255)            # szary (brak kontrolera)
    elif percent <= 20:
        color = (255, 0, 0, 255)                # czerwony
    elif percent <= 50:
        color = (255, 140, 0, 255)              # pomarańczowy
    else:
        color = (0, 200, 0, 255)                # zielony

    # Końcówka baterii (w tym samym kolorze)
    _rounded_rect(draw, (tip_left, tip_top, tip_right, tip_bottom),
                  tip_radius, fill=color)

    # Korpus baterii — cały wypełniony kolorem
    _rounded_rect(draw, (body_left, body_top, body_right, body_bottom),
                  corner_radius, fill=color)

    # Znak zapytania gdy brak kontrolera
    if percent is None:
        qm_color = (255, 255, 255, 220)
        cx, cy = (body_left + body_right) // 2, (body_top + body_bottom) // 2
        draw.ellipse((cx - 8, cy - 10, cx + 8, cy - 2),
                     outline=qm_color, width=3)
        draw.line((cx, cy - 2, cx, cy + 4), fill=qm_color, width=3)
        draw.ellipse((cx - 2, cy + 7, cx + 2, cy + 11), fill=qm_color)

    return img


# ---------------------------------------------------------------------------
# Aplikacja — tylko tray, bez okien
# ---------------------------------------------------------------------------
class App:
    POLL_SECONDS = 15

    def __init__(self):
        self._stop = threading.Event()

        self.icon = pystray.Icon(
            "xbox_battery",
            icon=make_tray_icon(None),
            title="Kontroler Xbox — szukam…",
            menu=pystray.Menu(
                pystray.MenuItem("Odśwież", self._on_refresh),
                pystray.MenuItem(
                    "Uruchamiaj z Windows",
                    self._on_toggle_autostart,
                    checked=lambda item: is_autostart_enabled(),
                ),
                pystray.MenuItem("Zamknij", self._on_quit),
            ),
        )

    def _on_refresh(self, icon, item):
        self._poll_once()

    def _on_toggle_autostart(self, icon, item):
        set_autostart(not is_autostart_enabled())

    def _on_quit(self, icon, item):
        self._stop.set()
        icon.stop()

    def _poll_once(self):
        percent, wired, connected = read_controller_battery()
        self.icon.icon = make_tray_icon(percent)

        if not connected:
            self.icon.title = "Kontroler Xbox — niepodłączony"
        elif wired:
            self.icon.title = "Kontroler Xbox\nPodłączony kablem (100%)"
        else:
            remaining = format_remaining_time(percent)
            self.icon.title = (
                f"Kontroler Xbox\n{percent}% — pozostało {remaining}"
            )

    def _poll_loop(self):
        while not self._stop.is_set():
            self._poll_once()
            self._stop.wait(self.POLL_SECONDS)

    def run(self):
        poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        poll_thread.start()
        self.icon.run()  # blokujące, kończy się po icon.stop()


if __name__ == "__main__":
    App().run()