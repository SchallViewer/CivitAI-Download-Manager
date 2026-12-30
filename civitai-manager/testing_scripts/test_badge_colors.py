from colorsys import rgb_to_hls
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication
from new_style.badge_colors import Badge, ColorWheel


def luminance(color):
    def linear(channel):
        value = int(channel, 16) / 255
        return value / 12.92 if value < 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return sum(linear(color[i:i + 2]) * weight for i, weight in zip((1, 3, 5), (0.2126, 0.7152, 0.0722)))


def test_palette_tracks_distinct_values_and_keeps_existing_assignments():
    names = ['style', 'character', 'Concept', ' CHARACTER ']
    wheel = ColorWheel(30, names)
    assert len(wheel.colors) == 3
    assert wheel.colors == ColorWheel(30, reversed(names)).colors
    assert wheel.color('Style') != wheel.color('character')
    assert wheel.color('style') == wheel.color(' STYLE ')
    original = wheel.colors.copy()
    wheel.register(f'custom {i}' for i in range(120))
    assert original.items() <= wheel.colors.items()
    assert len({bg for bg, _ in wheel.colors.values()}) == 123
    for bg, fg in wheel.colors.values():
        low, high = sorted((luminance(bg), luminance(fg)))
        assert (high + 0.05) / (low + 0.05) >= 4.5


def test_badges_keep_muted_backgrounds_and_readable_text_across_the_wheel():
    for degree in range(360):
        for index in range(len(ColorWheel.lightness_levels)):
            bg, fg = ColorWheel._colors(degree / 360, index)
            rgb = [int(bg[i:i+2], 16) / 255 for i in (1, 3, 5)]
            _, lightness, saturation = rgb_to_hls(*rgb)
            assert lightness <= 0.26
            assert saturation <= 0.25
            assert (luminance(fg) + 0.05) / (luminance(bg) + 0.05) >= 4.5


def test_each_badge_conveys_its_value_without_color():
    app = QApplication.instance() or QApplication([])
    for category, value in [('type', 'LoRA'), ('base', 'Anima'), ('tag', 'style')]:
        badge = Badge(category, value)
        assert badge.text() == value
        assert badge.toolTip() == value
        assert value in badge.accessibleName()
        badge.setText("New value")
        assert "New value" in badge.accessibleName()
