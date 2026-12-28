from theme import TOKENS


def _lin(value):
    value /= 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_normal_text_contrast():
    pairs = (
        (TOKENS.text, TOKENS.bg),
        (TOKENS.text_secondary, TOKENS.surface),
        (TOKENS.primary_text, TOKENS.bg),
        ("#ffffff", TOKENS.primary),
        ("#ffffff", TOKENS.success_bg),
        ("#ffffff", TOKENS.warning_bg),
        ("#ffffff", TOKENS.danger_bg),
        (TOKENS.danger_tonal_fg, TOKENS.danger_tonal_bg),
    )
    for foreground, background in pairs:
        assert contrast(foreground, background) >= 4.5


def test_disabled_icons_and_controls_contrast():
    assert contrast(TOKENS.icon_disabled, TOKENS.bg) >= 3.0
    assert contrast(TOKENS.disabled_fg, TOKENS.bg) >= 3.0
    assert contrast(TOKENS.border_strong, TOKENS.bg) >= 3.0