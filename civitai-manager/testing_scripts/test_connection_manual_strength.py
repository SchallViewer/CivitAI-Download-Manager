"""Typed values can exceed the slider limits without feedback clamping or sync loss."""

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from testing_scripts.test_connection_sync import panel, workflow, lora, sent, explorer_window


def type_strength(control, value):
    control.value.selectAll()
    QTest.keyClicks(control.value, str(value))
    QTest.keyClick(control.value, Qt.Key_Return)


def test_manual_strengths_round_trip_with_normal_slider_bounds(panel):
    panel.sync.receive(workflow(loras=[lora("Ink.safetensors")], manualStrengths=True))
    row = next(iter(panel.loras.values()))
    type_strength(row.model, 3.75)
    assert row.model.value.value() == row.clip.value.value() == 3.75
    assert row.model.slider.value() == row.model.slider.maximum() == 200
    row.separate.click()
    type_strength(row.clip, -4.5)
    assert row.clip.slider.value() == row.clip.slider.minimum() == -200
    panel.sync.flush()
    packet = sent(panel)
    assert packet["loras"] == [lora("Ink.safetensors", 3.75, -4.5)]
    panel.sync.receive(workflow("2", loras=[lora("Ink.safetensors", -999.75, 1250)],
                                manualStrengths=True, ack=packet["id"]))
    assert panel.snapshot("loras") == [lora("Ink.safetensors", -999.75, 1250)]
    row.model.slider.setValue(90)
    assert row.model.value.value() == 0.9
    assert row.clip.value.value() == 1250


def test_step_buttons_do_not_exceed_slider_range(panel):
    panel.sync.receive(workflow(loras=[lora("Ink.safetensors")], manualStrengths=True))
    row = next(iter(panel.loras.values()))
    type_strength(row.model, 2)
    plus = next(button for button in row.model.findChildren(QPushButton) if button.text() == "+")
    plus.click()
    assert row.model.value.value() == 2


def test_older_node_rejects_manual_strength_without_sending(panel):
    panel.sync.receive(workflow(loras=[lora("Ink.safetensors")]))
    row = next(iter(panel.loras.values()))
    type_strength(row.model, 3)
    panel.sync.flush()
    panel.sync.socket.sendTextMessage.assert_not_called()
    assert "update" in panel.sync.status.text().lower()
    assert row.model.value.value() == 3



def test_finite_manual_range_and_non_finite_input(panel):
    panel.sync.receive(workflow(loras=[lora("Ink.safetensors")], manualStrengths=True))
    row = next(iter(panel.loras.values()))
    for value in (1.7976931348623157e308, 5e-324, -123.456789):
        type_strength(row.model, value)
        assert row.model.value.value() == row.clip.value.value() == value
    for text in ("nan", "inf", "-inf", "1e500"):
        type_strength(row.model, text)
        assert row.model.value.value() == -123.456789


def test_manual_protocol_rejects_numbers_that_overflow_float():
    from new_style.connection_sync import valid_state

    for value in (10**500, True, float("nan"), float("inf")):
        assert not valid_state(dict(rev="1", checkpoint=None, manualStrengths=True,
                                    loras=[lora("Ink.safetensors", value)]))
