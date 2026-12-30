"""Allocate readable badge colors on a shared wheel, without a per-value color table."""
from colorsys import hls_to_rgb

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtWidgets import QLabel, QSizePolicy


class ColorWheel:
    """Space the initial catalog evenly, then bisect gaps without moving existing hues."""

    lightness_levels = (0.23, 0.21, 0.25, 0.20, 0.24)

    def __init__(self, start, values=()):
        self.start = start
        self.colors = {}
        self._assigned = set()
        self.register(values)

    def register(self, values):
        normalized = {str(v).strip().casefold() for v in values if v}
        names = sorted(normalized - self.colors.keys() - {''})
        for name in names:
            index = len(self.colors)
            if not index:
                self.initial_count = len(names)
            count = self.initial_count
            if index < count:
                fraction = index / count
            else:
                # After each round, twice as many gaps are available.
                slots = count << ((index // count).bit_length() - 1)
                fraction = (index - slots + 0.5) / slots
            hue = (self.start / 360 + fraction) % 1
            # Nearby hues can round to the same RGB value at low saturation.
            for offset in range(len(self.lightness_levels)):
                pair = self._colors(hue, index + offset)
                if pair not in self._assigned:
                    break
            self.colors[name] = pair
            self._assigned.add(pair)

    @classmethod
    def _colors(cls, hue, index):
        # In the 60/30/10 hierarchy, badges belong to the secondary surfaces.
        # Reserve vivid accents for selection and actions.
        lightness = cls.lightness_levels[index % len(cls.lightness_levels)]
        rgb = tuple(round(255 * v) for v in hls_to_rgb(hue, lightness, 0.20))
        return '#%02x%02x%02x' % rgb, '#d7d9df'

    def color(self, value):
        name = value.strip().casefold()
        if not name:
            return '#444444', '#ffffff'
        if name not in self.colors:
            self.register([name])
        return self.colors[name]


class Badge(QLabel):
    """A compact, shrinkable label. Keep the unabridged value accessible."""
    wheels = {'type': ColorWheel(256), 'base': ColorWheel(155), 'tag': ColorWheel(22)}
    category_names = {'type': 'Model type', 'base': 'Base model', 'tag': 'Tag'}

    def __init__(self, category, value=''):
        super().__init__()
        self.category = category
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setAlignment(Qt.AlignCenter)
        self.setText(value)

    def minimumSizeHint(self):
        return QSize(24, self.sizeHint().height())

    def setText(self, value):
        value = str(value or '').strip()
        super().setText(value)
        self.setToolTip(value)
        self.setAccessibleName(f"{self.category_names[self.category]} {value}" if value else "")
        if value:
            bg, fg = self.wheels[self.category].color(value)
            self.setStyleSheet(f"background-color: {bg}; color: {fg}; border-radius: 5px; "
                               "font: 600 12px 'Segoe UI'; padding: 4px 6px;")
