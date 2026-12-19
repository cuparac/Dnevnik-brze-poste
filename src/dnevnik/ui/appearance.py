"""Izgled programa: sistemski, svetli ili tamni (Datoteka → Izgled).

Izbor se čuva u bazi i primenjuje pri pokretanju, pre otvaranja prvog prozora. Na Windows-u tamni izgled koristi
probnu podršku wxWidgets-a (`MSWEnableDarkMode`); može se uključiti samo pre otvaranja prozora, pa promena važi od
sledećeg pokretanja. Na macOS-u se izgled menja odmah.
"""

from __future__ import annotations

import sys

import wx

from dnevnik.i18n import tr
from dnevnik.services.settings import get_setting, set_setting

SETTING = "izgled"
SYSTEM, LIGHT, DARK = "sistemski", "svetli", "tamni"
CHOICES = [(SYSTEM, tr("Sistemski (kao operativni sistem)")), (LIGHT, tr("Svetli")), (DARK, tr("Tamni"))]
VALUES = [value for value, _label in CHOICES]

APPLIED, RESTART, FAILED = "primenjeno", "posle ponovnog pokretanja", "nije uspelo"


def default_appearance(platform: str | None = None) -> str:
    """Dok korisnik ne izabere: Windows ostaje svetao kao ranije (tamni izgled je tamo probni i uključuje se samo
    izborom), macOS prati sistem kao ranije."""
    return LIGHT if (platform or sys.platform) == "win32" else SYSTEM


def saved_appearance(session) -> str:
    value = get_setting(session, SETTING, None)
    return value if value in VALUES else default_appearance()


def save_appearance(session, value: str) -> None:
    if value not in VALUES:
        raise ValueError(value)
    set_setting(session, SETTING, value)


def apply_at_startup(app: wx.App, value: str, platform: str | None = None) -> str:
    """Pre prvog prozora. Svetli izgled na Windows-u je podrazumevan (ništa se ne uključuje)."""
    platform = platform or sys.platform
    if platform == "win32":
        if value == LIGHT:
            return APPLIED
        flags = wx.PyApp.DarkMode_Always if value == DARK else wx.PyApp.DarkMode_Auto
        return APPLIED if app.MSWEnableDarkMode(flags) else FAILED
    return _set_appearance(app, value)


def apply_now(app: wx.App, value: str, platform: str | None = None) -> str:
    """Posle izbora u meniju: na Windows-u tek pri sledećem pokretanju, drugde odmah ako sistem dozvoljava."""
    if (platform or sys.platform) == "win32":
        return RESTART
    return _set_appearance(app, value)


def _set_appearance(app: wx.App, value: str) -> str:
    target = {SYSTEM: wx.App.Appearance.System, LIGHT: wx.App.Appearance.Light, DARK: wx.App.Appearance.Dark}[value]
    result = app.SetAppearance(target)
    if result == wx.App.AppearanceResult.Ok:
        return APPLIED
    if result == wx.App.AppearanceResult.CannotChange:
        return RESTART
    return FAILED


# --- boje koje program sam zadaje (ostale prate sistem) ------------------------------------
def is_dark() -> bool:
    """Tamna pozadina prozora (sistemski tamni izgled ili izabran „Tamni“)."""
    return wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW).GetLuminance() < 0.5


def pick(light: wx.Colour, dark: wx.Colour) -> wx.Colour:
    return dark if is_dark() else light


def error_field_bg() -> wx.Colour:
    """Pozadina polja sa neispravnim unosom (npr. datum u filteru)."""
    return pick(wx.Colour(255, 228, 228), wx.Colour(110, 40, 40))


def error_text() -> wx.Colour:
    return pick(wx.Colour(180, 0, 0), wx.Colour(255, 130, 130))


def tile_colours() -> tuple[wx.Colour, wx.Colour]:
    """(pozadina, tekst) zbirnih vrednosti u statistici."""
    return pick(wx.Colour(232, 239, 248), wx.Colour(36, 52, 74)), pick(wx.Colour(31, 58, 95), wx.Colour(214, 228, 246))
