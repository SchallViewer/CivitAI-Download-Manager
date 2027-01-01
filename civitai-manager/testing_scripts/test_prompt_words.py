import pytest

from new_style.prompt_words import toggle_trigger, trigger_used


@pytest.mark.parametrize("prompt, word, expected", [
    ("", "cat", "cat"),
    ("scatter, catgirl, bob_cat", "cat", "scatter, catgirl, bob_cat, cat"),
    ("catalog, ", "cat", "catalog, cat"),
    ("landscape,", "cat", "landscape, cat"),
    ("sky\n", "cat", "sky\ncat"),
    ("cat, landscape", "cat", "landscape"),
    ("landscape, cat", "cat", "landscape"),
    ("a, cat, b", "cat", "a, b"),
    ("a (cat:1.2) jumps", "cat", "a jumps"),
    ("a, [(cat:-.25)], clouds", "cat", "a, clouds"),
    ("[cat], [cat], dog", "cat", "dog"),
    ("(blue, cat), dog", "cat", "(blue), dog"),
    ("(cat, blue), dog", "cat", "(blue), dog"),
    ("cat, catgirl, cat", "cat", "catgirl"),
    ("Étoile, Blue   SKY, smoke", "blue sky", "Étoile, smoke"),
    ("a, (a+b.*:1.4), abbb", "a+b.*", "a, abbb"),
    ("a, x(y), other", "x(y)", "a, other"),
    ("cat,  blue\nBREAK\n[CAT], dog", "cat", "blue\nBREAK\ndog"),
    ("cat, dog", "", "cat, dog"),
])
def test_toggle_matches_only_complete_literal_triggers(prompt, word, expected):
    assert toggle_trigger(prompt, word) == expected
    if word:
        assert trigger_used(prompt, word) != trigger_used(expected, word)
