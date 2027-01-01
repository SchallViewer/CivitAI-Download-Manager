"""Removing the last term must keep the weight on surviving terms."""

from new_style.prompt_words import toggle_trigger


def test_removing_final_word_does_not_leave_an_empty_weighted_term():
    assert toggle_trigger("sky, (ink, cat:1.2), dog", "cat") == "sky, (ink:1.2), dog"
    assert toggle_trigger("(cat, cat:1.2)", "cat") == ""
    assert toggle_trigger("((blue cat:-.4))", "cat") == "((blue:-.4))"
