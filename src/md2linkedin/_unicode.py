"""Unicode Mathematical Sans-Serif and Monospace character mapping functions.

Converts ASCII letters and digits to their Unicode Mathematical
Sans-Serif and Monospace equivalents, enabling bold, italic, bold-italic
and monospace styling in plain-text environments like LinkedIn. Greek
letters take bold, italic and bold-italic styling too, and accented Latin
and Greek letters become the styled base letter followed by combining marks.
Unicode has no styled letters for any other script.
"""

from __future__ import annotations

import string
import unicodedata
from typing import Final, Literal

__all__ = [
    "apply_style",
    "to_monospace",
    "to_sans_bold",
    "to_sans_bold_italic",
    "to_sans_italic",
]

# The styles ``apply_style`` accepts.
_BOLD: Final = "bold"
_ITALIC: Final = "italic"
_BOLD_ITALIC: Final = "bold_italic"

# ── Unicode block offsets ──────────────────────────────────────────────────────
# Reference: Unicode Mathematical Alphanumeric Symbols (U+1D400–U+1D7FF)

_SANS_BOLD_UPPER = 0x1D5D4  # 𝗔
_SANS_BOLD_LOWER = 0x1D5EE  # 𝗮
_SANS_BOLD_DIGIT = 0x1D7EC  # 𝟬

_SANS_ITALIC_UPPER = 0x1D608  # 𝘈
_SANS_ITALIC_LOWER = 0x1D622  # 𝘢

_SANS_BOLD_ITALIC_UPPER = 0x1D63C  # 𝘼
_SANS_BOLD_ITALIC_LOWER = 0x1D656  # 𝙖

_MONOSPACE_UPPER = 0x1D670  # 𝙰
_MONOSPACE_LOWER = 0x1D68A  # 𝚊
_MONOSPACE_DIGIT = 0x1D7F6  # 𝟶

# Unicode has bold and bold-italic Greek only in sans-serif, and italic Greek
# only in serif, so italic Greek is the closest available match. There is no
# monospace Greek.
_SANS_BOLD_GREEK_UPPER = 0x1D756  # 𝝖
_SANS_BOLD_GREEK_LOWER = 0x1D770  # 𝝰

_ITALIC_GREEK_UPPER = 0x1D6E2  # 𝛢
_ITALIC_GREEK_LOWER = 0x1D6FC  # 𝛼

_SANS_BOLD_ITALIC_GREEK_UPPER = 0x1D790  # 𝞐
_SANS_BOLD_ITALIC_GREEK_LOWER = 0x1D7AA  # 𝞪

# The order of each styled Greek alphabet. ``ϴ`` fills the slot of the
# unassigned U+03A2 between ``Ρ`` and ``Σ``, and ``ς`` sits between ``ρ`` and
# ``σ``, as in the Greek and Coptic block.
_GREEK_UPPERCASE = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡϴΣΤΥΦΧΨΩ"
_GREEK_LOWERCASE = "αβγδεζηθικλμνξοπρςστυφχψω"

# Every precomposed Latin or Greek letter whose canonical decomposition starts
# with a styled letter lies in Latin-1 Supplement through Latin Extended-B, in
# Greek and Coptic, or in Latin Extended Additional and Greek Extended.
_ACCENTED_RANGES = (range(0xC0, 0x250), range(0x370, 0x400), range(0x1E00, 0x2000))


# ── Translation tables ─────────────────────────────────────────────────────────


def _build_table(
    upper: int,
    lower: int,
    digit: int | None = None,
    greek: tuple[int, int] | None = None,
) -> dict[int, int | str]:
    """Build a :meth:`str.translate` table for one Unicode style block.

    The table is derived from the codepoints of the block's styled ``A``,
    ``a``, ``0``, and the styled ``Α`` and ``α`` in *greek*. *digit* is
    ``None`` for the italic blocks, which have no digits, and *greek* is
    ``None`` for monospace, which has no Greek. Characters absent from the
    table are left unchanged.

    Unicode has no styled forms of accented letters, so each precomposed Latin
    or Greek letter maps to its NFD form with the base letter styled: ``é``
    becomes styled ``e`` followed by U+0301 COMBINING ACUTE ACCENT, which
    renders as a styled ``é``. Letters without a decomposition, such as ``ß``
    and ``ł``, stay plain. Only the Latin and Greek blocks are decomposed, so
    Hangul syllables and other scripts are never split apart.
    """
    blocks = [(string.ascii_uppercase, upper), (string.ascii_lowercase, lower)]
    if digit is not None:
        blocks.append((string.digits, digit))
    if greek is not None:
        greek_upper, greek_lower = greek
        blocks += [(_GREEK_UPPERCASE, greek_upper), (_GREEK_LOWERCASE, greek_lower)]
    table: dict[int, int | str] = {
        ord(char): base + offset
        for chars, base in blocks
        for offset, char in enumerate(chars)
    }
    for codepoint in (cp for block in _ACCENTED_RANGES for cp in block):
        base, *marks = unicodedata.normalize("NFD", chr(codepoint))
        styled = table.get(ord(base))
        if marks and isinstance(styled, int):
            table[codepoint] = chr(styled) + "".join(marks)
    return table


_SANS_BOLD_TABLE = _build_table(
    _SANS_BOLD_UPPER,
    _SANS_BOLD_LOWER,
    _SANS_BOLD_DIGIT,
    (_SANS_BOLD_GREEK_UPPER, _SANS_BOLD_GREEK_LOWER),
)
_SANS_ITALIC_TABLE = _build_table(
    _SANS_ITALIC_UPPER,
    _SANS_ITALIC_LOWER,
    None,
    (_ITALIC_GREEK_UPPER, _ITALIC_GREEK_LOWER),
)
_SANS_BOLD_ITALIC_TABLE = _build_table(
    _SANS_BOLD_ITALIC_UPPER,
    _SANS_BOLD_ITALIC_LOWER,
    None,
    (_SANS_BOLD_ITALIC_GREEK_UPPER, _SANS_BOLD_ITALIC_GREEK_LOWER),
)
_MONOSPACE_TABLE = _build_table(_MONOSPACE_UPPER, _MONOSPACE_LOWER, _MONOSPACE_DIGIT)


# ── Public mapping functions ───────────────────────────────────────────────────


def to_sans_bold(text: str) -> str:
    """Convert text to Unicode Mathematical Sans-Serif Bold.

    ASCII uppercase letters, lowercase letters, digits, and Greek letters are
    mapped to their bold sans-serif counterparts. Accented Latin and Greek
    letters become the bold base letter followed by combining marks. All
    other characters (spaces, punctuation, ``ß``, emojis, and other scripts
    such as Devanagari or Chinese) pass through unchanged.

    Args:
        text: The input string to convert.

    Returns:
        A new string with ASCII alphanumerics replaced by bold sans-serif
        Unicode equivalents.

    Examples:
        >>> to_sans_bold("Hello, World! 123")
        '𝗛𝗲𝗹𝗹𝗼, 𝗪𝗼𝗿𝗹𝗱! 𝟭𝟮𝟯'

        >>> to_sans_bold("café") == "𝗰𝗮𝗳𝗲\u0301"
        True

        >>> to_sans_bold("Ωμέγα") == "𝝮𝝻𝝴\u0301𝝲𝝰"
        True

        >>> to_sans_bold("")
        ''

    """
    return text.translate(_SANS_BOLD_TABLE)


def to_sans_italic(text: str) -> str:
    """Convert text to Unicode Mathematical Sans-Serif Italic.

    ASCII uppercase and lowercase letters are mapped to their italic
    sans-serif counterparts, and Greek letters to serif italic ones, since
    Unicode has no sans-serif italic Greek. Accented Latin and Greek letters
    become the italic base letter followed by combining marks. Digits and all
    other characters pass through unchanged (there are no italic digit
    codepoints in this Unicode block).

    Args:
        text: The input string to convert.

    Returns:
        A new string with ASCII letters replaced by italic sans-serif
        Unicode equivalents.

    Examples:
        >>> to_sans_italic("Hello, World!")
        '𝘏𝘦𝘭𝘭𝘰, 𝘞𝘰𝘳𝘭𝘥!'

        >>> to_sans_italic("price: $42")
        '𝘱𝘳𝘪𝘤𝘦: $42'

        >>> to_sans_italic("")
        ''

    """
    return text.translate(_SANS_ITALIC_TABLE)


def to_sans_bold_italic(text: str) -> str:
    """Convert text to Unicode Mathematical Sans-Serif Bold Italic.

    ASCII uppercase, lowercase, and Greek letters are mapped to their
    bold-italic sans-serif counterparts. Accented Latin and Greek letters
    become the bold-italic base letter followed by combining marks. Digits
    and all other characters pass through unchanged.

    Args:
        text: The input string to convert.

    Returns:
        A new string with ASCII letters replaced by bold-italic sans-serif
        Unicode equivalents.

    Examples:
        >>> to_sans_bold_italic("Hello, World!")
        '𝙃𝙚𝙡𝙡𝙤, 𝙒𝙤𝙧𝙡𝙙!'

        >>> to_sans_bold_italic("")
        ''

    """
    return text.translate(_SANS_BOLD_ITALIC_TABLE)


def to_monospace(text: str) -> str:
    """Convert text to Unicode Mathematical Monospace.

    ASCII uppercase letters, lowercase letters, and digits are mapped to
    their monospace counterparts. Accented Latin letters become the
    monospace base letter followed by combining marks. All other characters
    (spaces, punctuation, ``ß``, emojis, and other scripts, including Greek,
    which has no monospace form) pass through unchanged.

    Args:
        text: The input string to convert.

    Returns:
        A new string with ASCII alphanumerics replaced by monospace
        Unicode equivalents.

    Examples:
        >>> to_monospace("Hello, World! 123")
        '𝙷𝚎𝚕𝚕𝚘, 𝚆𝚘𝚛𝚕𝚍! 𝟷𝟸𝟹'

        >>> to_monospace("café") == "𝚌𝚊𝚏𝚎\u0301"
        True

        >>> to_monospace("")
        ''

    """
    return text.translate(_MONOSPACE_TABLE)


def apply_style(text: str, style: Literal["bold", "italic", "bold_italic"]) -> str:
    """Apply a Unicode sans-serif style to text.

    A convenience dispatcher that routes to the appropriate mapping function
    based on the requested style. Useful when the style is determined
    dynamically at runtime.

    Args:
        text: The input string to convert.
        style: One of ``"bold"``, ``"italic"``, or ``"bold_italic"``.

    Returns:
        A new string with the requested Unicode style applied.

    Raises:
        ValueError: If *style* is not one of the three accepted values.

    Examples:
        >>> apply_style("hello", "bold")
        '𝗵𝗲𝗹𝗹𝗼'

        >>> apply_style("hello", "italic")
        '𝘩𝘦𝘭𝘭𝘰'

        >>> apply_style("hello", "bold_italic")
        '𝙝𝙚𝙡𝙡𝙤'

    """
    if style == _BOLD:
        return to_sans_bold(text)
    if style == _ITALIC:
        return to_sans_italic(text)
    if style == _BOLD_ITALIC:
        return to_sans_bold_italic(text)
    msg = f"Unknown style {style!r}. Expected 'bold', 'italic', or 'bold_italic'."
    raise ValueError(msg)
