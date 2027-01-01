"""Strength inputs always accept a leading decimal point, regardless of OS locale."""
from PyQt5.QtCore import QLocale, Qt
from PyQt5.QtTest import QTest

from testing_scripts.test_explorer_design import explorer_window


def test_dot_floats_on_comma_locale(explorer_window):
    panel = explorer_window.connection_panel
    panel.setLocale(QLocale("es_ES"))
    panel.select(dict(id=1, type="LORA", _downloaded_versions=[10]))
    row = panel.loras["1"]
    row.separate.click()
    for strength, text, expected in [(row.model, ".4", 0.4), (row.clip, "-.35", -0.35)]:
        field = strength.value
        field.selectAll()
        QTest.keyClicks(field, text)
        QTest.keyClick(field, Qt.Key_Return)
        assert field.value() == expected
        assert field.text() == f"{expected:.2f}"
        assert strength.slider.value() == round(expected * 100)
    assert row.model.value.value() == 0.4


def test_step_buttons_use_five_hundredths_and_respect_linking(explorer_window):
    from PyQt5.QtWidgets import QPushButton

    panel = explorer_window.connection_panel
    panel.select(dict(id=1, type="LORA", _downloaded_versions=[10]))
    row = panel.loras["1"]
    buttons = {b.text(): b for b in row.model.findChildren(QPushButton)}
    buttons["−"].click()
    assert row.model.value.value() == row.clip.value.value() == 0.95
    row.separate.click()
    buttons["+"].click()
    assert row.model.value.value() == 1
    assert row.clip.value.value() == 0.95
