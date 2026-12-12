"""Accent colors (themes) for C_A OS.

The accent palette is FIXED and shared with the site (``site/premium.js``):
the same keys and the same hex values on both sides. The color is stored
as a palette KEY (for example ``"laranja"``), never as a free hex value,
so a profile can only ever name a color from this list. The test in
``tests/test_site.py`` fails if the two palettes ever disagree.

Accent colors are a Premium/Plus perk: free and Starter users keep the
default accent. ``themes`` itself does not enforce that — the tier check
lives in ``admin.compute_premium_tier`` and the callers gate on it.
"""

from typing import Optional

# The fixed accent palette, shared with the site. ``laranja`` is the
# default accent on both the site and the OS desktop.
PALETTE = {
    "laranja": "#ff6b2c",
    "azul": "#3478f6",
    "verde": "#3fce7c",
    "roxo": "#8b5cf6",
    "rosa": "#ec4899",
    "vermelho": "#ef4444",
    "amarelo": "#eab308",
    "ciano": "#06b6d4",
}

DEFAULT_ACCENT_KEY = "laranja"
DEFAULT_ACCENT_HEX = PALETTE[DEFAULT_ACCENT_KEY]


def is_valid_accent_key(key: object) -> bool:
    """True only for a key from the fixed palette."""
    return isinstance(key, str) and key in PALETTE


def palette_hex(key: object) -> Optional[str]:
    """The hex value for a palette key, or None for an unknown key."""
    if not is_valid_accent_key(key):
        return None
    return PALETTE[key]  # type: ignore[index]


def ansi_256_code(hex_value: str) -> Optional[int]:
    """The xterm 256-color code closest to a ``#rrggbb`` hex value.

    Returns None for anything that is not a well-formed hex color, so
    callers can fall back to plain text instead of emitting garbage.
    """
    if not isinstance(hex_value, str):
        return None
    text = hex_value.strip()
    if len(text) != 7 or not text.startswith("#"):
        return None
    try:
        red = int(text[1:3], 16)
        green = int(text[3:5], 16)
        blue = int(text[5:7], 16)
    except ValueError:
        return None

    def channel(value: int) -> int:
        if value < 48:
            return 0
        if value < 115:
            return 1
        return round((value - 55) / 40)

    return 16 + 36 * channel(red) + 6 * channel(green) + channel(blue)


def ansi_fg_for_hex(hex_value: str) -> str:
    """The ANSI foreground escape for a hex color, or "" when unusable."""
    code = ansi_256_code(hex_value)
    if code is None:
        return ""
    return "\033[38;5;%dm" % code
