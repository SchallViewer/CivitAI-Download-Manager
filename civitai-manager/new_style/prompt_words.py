"""Literal trigger matching and edits for a single CLIP prompt."""

import re


_GROUP_END = re.compile(r"(?::[ \t]*[+-]?(?:\d+(?:\.\d*)?|\.\d+)[ \t]*)?(\)|\])")


def _pattern(word):
    # CivitAI words can contain punctuation, including regex metacharacters.
    literal = r"\s+".join(re.escape(part) for part in word.split())
    return re.compile(r"(?<!\w)" + literal + r"(?!\w)", re.IGNORECASE)


def trigger_used(text, word):
    return bool(word.strip() and _pattern(word).search(text))


def _remove(before, after):
    # Include enclosing emphasis only when the trigger occupies the whole group.
    while True:
        left, right = before.rstrip(" \t"), after.lstrip(" \t")
        end = _GROUP_END.match(right)
        if not left.endswith(("(", "[")) or left.endswith(("\\(", "\\[")):
            break
        closing = ")" if left.endswith("(") else "]"
        if not end or end.group(1) != closing:
            break
        before, after = left[:-1], right[end.end():]

    if end or not right or right.startswith(("\n", "\r")):
        if left.endswith(","):
            left = left[:-1].rstrip(" \t")
        return left + right
    if not left or left.endswith((",", "(", "[", "\n", "\r")):
        if right.startswith(","):
            right = right[1:].lstrip(" \t")
        return before + right
    if right.startswith((",", ".", ";", "!", "?")):
        return left + right
    return before + (right if before != left else after)


def toggle_trigger(text, word):
    """Append a missing trigger or remove every complete occurrence of a used one."""
    word = word.strip()
    if not word:
        return text
    matches = list(_pattern(word).finditer(text))
    if matches:
        for match in reversed(matches):
            text = _remove(text[:match.start()], text[match.end():])
        return text
    if not text.strip() or text.endswith(("\n", "\r")):
        return text + word
    if text.rstrip().endswith(","):
        return text + ("" if text[-1].isspace() else " ") + word
    return text + ", " + word
