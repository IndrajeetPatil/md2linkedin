"""Markdown to LinkedIn-ready Unicode text conversion.

``comrak`` renders the Markdown as HTML, and ``Renderer`` walks the
``selectolax`` tree of that HTML, writing its text with the Unicode styles of
the enclosing tags applied.
"""

# Python 3.15+ (PEP 810) defers these imports until first use, so that
# ``import md2linkedin``, ``--help`` and ``--version`` skip loading the parser
# extensions. Earlier versions ignore this and import eagerly.
__lazy_modules__ = ["comrak", "selectolax.lexbor"]

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

import comrak
from selectolax.lexbor import LexborHTMLParser, LexborNode

from md2linkedin._unicode import (
    _MONOSPACE_TABLE,
    _SANS_BOLD_ITALIC_TABLE,
    _SANS_BOLD_TABLE,
    _SANS_ITALIC_TABLE,
)

_ENCODING = "utf-8"

# selectolax spells a text node's tag this way.
_TEXT_TAG = "-text"

# The styles a tag can switch on for the text inside it; ``_emit_text`` applies
# them. Spelled as a type so that pushing or popping a misspelt style is a type
# error (``in`` checks are not narrowed, so keep those in step by hand).
type _Style = Literal["bold", "italic", "upper", "monospace"]
_BOLD: Final = "bold"
_ITALIC: Final = "italic"
_UPPER: Final = "upper"
_MONOSPACE: Final = "monospace"

_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
# Tags that render as their own paragraph, separated by a blank line.
_BLOCK_TAGS = frozenset({"p", "pre", "blockquote", "table"})
# Tags that only switch a style on for the text they wrap.
_STYLE_TAGS: dict[str, _Style] = {
    "strong": _BOLD,
    "b": _BOLD,
    "em": _ITALIC,
    "i": _ITALIC,
}
_LIST_TAGS = frozenset({"ul", "ol"})
_CELL_TAGS = frozenset({"th", "td"})
# Tags whose children are rows and cells rather than prose, so the whitespace
# between them is layout rather than content.
_TABLE_TAGS = frozenset({"table", "thead", "tbody", "tfoot", "tr"})
# Tags with handling of their own.
_TITLE_TAG = "h1"
_ORDERED_LIST_TAG = "ol"
_ITEM_TAG = "li"
_ROW_TAG = "tr"
_HEADER_CELL_TAG = "th"
_LINK_TAG = "a"
_IMAGE_TAG = "img"
_LINE_BREAK_TAG = "br"
# Raw HTML whose content is meant for the browser, not for the reader.
_SKIPPED_TAGS = frozenset({"script", "style"})

_BULLETS = ("•", "‣", "◦", "▪")
_HEADING_RULE = "━" * 40
_CELL_SEPARATOR = " | "
_TRAILING_SPACE = re.compile(r"[ \t]+(?=\n)")


@dataclass
class _Link:
    """An open ``<a>`` element and the styled text collected inside it."""

    url: str
    title: str
    text: list[str]


@dataclass
class _ListLevel:
    """An open ``<ul>``/``<ol>`` element and the next number to hand out."""

    ordered: bool
    number: int


# Marks each letter that a style leaves plain when ``find_unstyled`` renders.
# comrak turns NUL in its input into U+FFFD, so no source text can carry one.
_PLAIN_MARK = "\0"


def _stays_plain(char: str, table: dict[int, int | str]) -> bool:
    """Report whether a style leaves a letter plain for want of a styled form.

    Letters that are styled already, such as pasted Mathematical
    Alphanumeric letters or ``ℎ``, decompose with a ``<font>`` tag and need
    no styled form.
    """
    return (
        char.isalpha()
        and ord(char) not in table
        and not unicodedata.decomposition(char).startswith("<font>")
    )


def _is_edge(char: str) -> bool:
    """Report whether a character is punctuation or a symbol, such as a quote."""
    return unicodedata.category(char)[0] in {"P", "S"}


def _trim_word(word: str) -> str:
    """Strip the punctuation and symbols around a word with a letter in it.

    The letter stops both scans, so neither needs a bound.
    """
    start = 0
    while _is_edge(word[start]):
        start += 1
    end = len(word)
    while _is_edge(word[end - 1]):
        end -= 1
    return word[start:end]


def _list_start(node: LexborNode) -> int:
    """Read the first number of an ordered list, defaulting to one."""
    start = node.attributes.get("start")
    if start is None:
        return 1
    try:
        return int(start)
    except ValueError:
        # Empty or not a number: raw HTML can spell it any way it likes.
        return 1


def _leads_a_list_item(node: LexborNode) -> bool:
    """Report whether the node is the first block inside a list item."""
    parent = node.parent
    return parent is not None and parent.tag == _ITEM_TAG and node.prev is None


def _follows_a_cell(node: LexborNode) -> bool:
    """Report whether another cell precedes the node in its row."""
    sibling = node.prev
    while sibling is not None:
        if sibling.tag in _CELL_TAGS:
            return True
        sibling = sibling.prev
    return False


class Renderer:
    """Renders a parsed HTML tree as LinkedIn-ready styled plain text."""

    def __init__(
        self,
        *,
        preserve_links: bool,
        monospace_code: bool,
        mark_plain: bool = False,
    ) -> None:
        self.preserve_links: bool = preserve_links
        # Write styled text unstyled, with ``_PLAIN_MARK`` before each letter
        # the style would leave plain, for ``find_unstyled`` to collect.
        self.mark_plain: bool = mark_plain
        # Code is just another style tag when it is to be monospaced, and plain
        # text, like any tag without a style, when it is not.
        self.style_tags: dict[str, _Style] = (
            {**_STYLE_TAGS, "code": _MONOSPACE} if monospace_code else _STYLE_TAGS
        )
        self.out: list[str] = []
        # Newlines at the end of ``out``, tracked so that block separation
        # does not have to re-join everything rendered so far.
        self.trailing: int = 0
        self.styles: list[_Style] = []
        self.lists: list[_ListLevel] = []
        self.links: list[_Link] = []

    def render(self, root: LexborNode | None) -> str:
        """Render the tree under ``root`` and return the text."""
        if root is not None:
            self.visit(root)
        return "".join(self.out)

    def visit(self, node: LexborNode) -> None:
        """Recursively render a node and its children."""
        tag = node.tag
        if tag == _TEXT_TAG:
            self._visit_text(node)
            return
        # Lexbor leaves only exotic non-element nodes unnamed, with nothing to render.
        if tag is None or tag in _SKIPPED_TAGS:
            return
        if tag == _ITEM_TAG:
            # An item renders its own children, because everything it holds
            # has to line up under the marker.
            self._visit_item(node)
            return

        self._enter(node, tag)
        self._visit_children(node)
        self._exit(tag)

    def _visit_children(self, node: LexborNode) -> None:
        child = node.child
        while child is not None:
            self.visit(child)
            child = child.next

    # ── output ────────────────────────────────────────────────────────────────

    def _append(self, text: str) -> None:
        """Write rendered text, keeping the trailing-newline count in step."""
        if not text:
            return
        self.out.append(text)
        self.trailing = len(text) - len(text.rstrip("\n"))

    def _write(self, text: str) -> None:
        """Write styled text to the innermost open link, or to the output."""
        if self.links:
            self.links[-1].text.append(text)
        else:
            self._append(text)

    def _emit_newlines(self, count: int) -> None:
        """Pad the output so that it ends in at least ``count`` newlines."""
        padding = "\n" * (count - self.trailing)
        if padding:
            self.out.append(padding)
            self.trailing = count

    def _emit_text(self, text: str | None) -> None:
        """Write text with the styles of the enclosing tags applied."""
        # Empty text is not worth a check of its own: styling leaves it empty,
        # and ``_append`` drops it.
        if text is None:
            return
        # Unicode has no monospace bold, italic or capitals, so monospace takes
        # precedence over the other styles rather than being mapped over them.
        if _MONOSPACE in self.styles:
            table = _MONOSPACE_TABLE
        else:
            if _UPPER in self.styles:
                text = text.upper()
            if _BOLD in self.styles and _ITALIC in self.styles:
                table = _SANS_BOLD_ITALIC_TABLE
            elif _BOLD in self.styles:
                table = _SANS_BOLD_TABLE
            elif _ITALIC in self.styles:
                table = _SANS_ITALIC_TABLE
            else:
                self._write(text)
                return
        if not self.mark_plain:
            self._write(text.translate(table))
        elif text.isascii():
            # Every ASCII letter has a styled form.
            self._write(text)
        else:
            self._write(
                "".join(
                    _PLAIN_MARK + char if _stays_plain(char, table) else char
                    for char in text
                ),
            )

    # ── tags ──────────────────────────────────────────────────────────────────

    def _visit_text(self, node: LexborNode) -> None:
        parent = node.parent
        # Between rows and cells, whitespace is layout rather than content.
        # ``text()`` is only reached there, and unlike ``text_content`` it is
        # typed as always returning a string; it also costs three times as
        # much, which matters on the hot path below but not here.
        if parent is not None and parent.tag in _TABLE_TAGS and not node.text().strip():
            return
        self._emit_text(node.text_content)

    def _enter(self, node: LexborNode, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self._start_block(node)
        elif tag in _HEADING_TAGS:
            self._start_heading(node, tag)
        elif tag in _LIST_TAGS:
            self._start_list(node, tag)
        elif tag in _CELL_TAGS:
            self._start_cell(node, tag)
        elif tag == _ROW_TAG:
            self._emit_newlines(1)
        else:
            self._enter_inline(node, tag)

    def _enter_inline(self, node: LexborNode, tag: str) -> None:
        style = self.style_tags.get(tag)
        if style is not None:
            self.styles.append(style)
        elif tag == _LINK_TAG:
            self._start_link(node)
        elif tag == _IMAGE_TAG:
            self._emit_text(node.attributes.get("alt"))
        elif tag == _LINE_BREAK_TAG:
            self._emit_newlines(1)

    def _exit(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self._emit_newlines(2)
        elif tag in _HEADING_TAGS:
            self._end_heading(tag)
        elif tag in _LIST_TAGS:
            self._end_list()
        elif tag == _HEADER_CELL_TAG:
            # ``_start_cell`` turns a header cell bold; nothing else in a
            # table changes the style stack.
            self.styles.remove(_BOLD)
        else:
            self._exit_inline(tag)

    def _exit_inline(self, tag: str) -> None:
        style = self.style_tags.get(tag)
        if style is not None:
            self.styles.remove(style)
        elif tag == _LINK_TAG:
            self._end_link()

    def _start_block(self, node: LexborNode) -> None:
        # The first block of a list item continues the line the marker opened;
        # every other block starts after a blank line. Leading newlines are
        # stripped from the finished document, so the first block is not a
        # special case here.
        if not _leads_a_list_item(node):
            self._emit_newlines(2)

    def _start_heading(self, node: LexborNode, tag: str) -> None:
        self._start_block(node)
        self.styles.append(_BOLD)
        if tag == _TITLE_TAG:
            self.styles.append(_UPPER)
            self._append(_HEADING_RULE)
            self._emit_newlines(1)

    def _end_heading(self, tag: str) -> None:
        self.styles.remove(_BOLD)
        if tag == _TITLE_TAG:
            self.styles.remove(_UPPER)
            self._emit_newlines(1)
            self._append(_HEADING_RULE)
        self._emit_newlines(2)

    def _start_list(self, node: LexborNode, tag: str) -> None:
        # A nested list carries on the line its parent item started, so it
        # only needs a line break rather than a blank line.
        if self.lists:
            self._emit_newlines(1)
        else:
            self._start_block(node)
        self.lists.append(
            _ListLevel(ordered=tag == _ORDERED_LIST_TAG, number=_list_start(node)),
        )

    def _end_list(self) -> None:
        self.lists.pop()
        if not self.lists:
            self._emit_newlines(2)

    def _visit_item(self, node: LexborNode) -> None:
        self._emit_newlines(1)
        marker = self._item_marker()
        body, gap = self._render_apart(node)
        # Everything after the first line of an item is indented to the
        # column the marker opened, so nested lists, continuation paragraphs
        # and wrapped lines all sit inside the item.
        self._append(marker + body.replace("\n", "\n" + " " * len(marker)))
        # A loose item ends in a blank line, which separates it from the next.
        self._emit_newlines(gap)

    def _item_marker(self) -> str:
        if not self.lists:
            # A stray ``<li>`` in raw HTML is not an item of anything, so it
            # gets a line of its own and no marker.
            return ""
        level = self.lists[-1]
        if level.ordered:
            # Items are numbered on from the list's start value, whatever
            # numbers the source used.
            marker = f"{level.number}. "
            level.number += 1
            return marker
        depth = len(self.lists) - 1
        return _BULLETS[min(depth, len(_BULLETS) - 1)] + " "

    def _render_apart(self, node: LexborNode) -> tuple[str, int]:
        """Render the children of a node on their own, away from the output.

        Returns the rendered text and the number of newlines it ends in.
        """
        held_out, held_trailing = self.out, self.trailing
        self.out = []
        self.trailing = 0
        self._visit_children(node)
        rendered = "".join(self.out)
        self.out, self.trailing = held_out, held_trailing
        body = rendered.rstrip("\n")
        return body, len(rendered) - len(body)

    def _start_cell(self, node: LexborNode, tag: str) -> None:
        if _follows_a_cell(node):
            self._append(_CELL_SEPARATOR)
        if tag == _HEADER_CELL_TAG:
            self.styles.append(_BOLD)

    def _start_link(self, node: LexborNode) -> None:
        attrs = node.attributes
        self.links.append(
            _Link(
                url=attrs.get("href") or "",
                title=attrs.get("title") or "",
                text=[],
            ),
        )

    def _end_link(self) -> None:
        link = self.links.pop()
        text = "".join(link.text)
        if not self.preserve_links:
            self._write(text)
        elif text == link.url:
            # An autolink: the URL is its own display text.
            self._write(f"<{text}>")
        else:
            title = f' "{link.title}"' if link.title else ""
            self._write(f"[{text}]({link.url}{title})")


def _render(
    text: str,
    *,
    monospace_code: bool,
    preserve_links: bool = False,
    mark_plain: bool = False,
) -> str:
    """Parse Markdown and render it, returning the rendered text."""
    render_options = comrak.RenderOptions()
    render_options.compact_html = True
    # Raw HTML is passed through to the parser below, which reads the text out
    # of it. Nothing is ever rendered as HTML, so nothing can be injected.
    render_options.unsafe_ = True

    extensions = comrak.ExtensionOptions()
    extensions.strikethrough = True
    extensions.table = True
    extensions.autolink = True
    # ``==text==`` becomes ``<mark>``, which the renderer unwraps like any
    # other tag it has no style for, so the markers do not reach the output.
    extensions.highlight = True

    html = comrak.render_markdown(
        text,
        extension_options=extensions,
        render_options=render_options,
    )

    renderer = Renderer(
        preserve_links=preserve_links,
        monospace_code=monospace_code,
        mark_plain=mark_plain,
    )
    return renderer.render(LexborHTMLParser(html).root)


def convert(
    text: str,
    *,
    preserve_links: bool = False,
    monospace_code: bool = True,
) -> str:
    """Convert Markdown text to LinkedIn-compatible Unicode plain text.

    Args:
        text: The Markdown source string.
        preserve_links: When ``True``, link syntax (``[text](url)``) is left
            unchanged in the output instead of being reduced to display text.
        monospace_code: When ``True`` (the default), inline code spans and
            fenced code blocks are rendered in Unicode Mathematical Monospace.
            When ``False``, code is kept as plain text, with the backticks
            and fences stripped.

    Returns:
        A plain-text string suitable for pasting into LinkedIn.

    """
    if not text.strip():
        return ""

    out = _render(text, preserve_links=preserve_links, monospace_code=monospace_code)
    # An item that holds nothing but a nested list leaves its marker alone on
    # a line; no line is meant to end in blank space.
    return _TRAILING_SPACE.sub("", out).strip() + "\n"


def find_unstyled(text: str, *, monospace_code: bool = True) -> list[str]:
    """List the styled words that keep plain letters in the converted text.

    Unicode has bold, italic, and monospace letters only for Latin, Greek
    (no monospace), and digits (no italic). Letters of every other script,
    such as Cyrillic, Arabic, Devanagari, Chinese, Japanese, or Korean, and a
    few Latin letters such as ``ß``, have no styled form, so :func:`convert`
    leaves them plain inside bold, italic, headings, and code. Use this to
    warn the writer before they post.

    Args:
        text: The Markdown source string.
        monospace_code: Whether code is styled, as in :func:`convert`. When
            ``False``, code is plain anyway, so its words are not listed.

    Returns:
        The words with plain letters, stripped of surrounding punctuation, in
        order of first appearance and without repeats. Words in an H1 are
        listed in capitals, as :func:`convert` writes them.

    Examples:
        >>> find_unstyled("**देवनागरी** (Devanagari) *script*")
        ['देवनागरी']

        >>> find_unstyled("`Привет` and **Ωμέγα**")
        ['Привет']

        >>> find_unstyled("`Привет`", monospace_code=False)
        []

    """
    if not text.strip():
        return []
    rendered = _render(text, monospace_code=monospace_code, mark_plain=True)
    # Words are split in the finished text, so a word that inline markup
    # breaks into several text nodes is still one word.
    words = (
        _trim_word(word.replace(_PLAIN_MARK, ""))
        for word in rendered.split()
        if _PLAIN_MARK in word
    )
    return list(dict.fromkeys(words))


def convert_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    *,
    preserve_links: bool = False,
    monospace_code: bool = True,
) -> Path:
    """Convert a Markdown file and write the result to a ``.txt`` file.

    Args:
        input_path: Path to the Markdown source file.
        output_path: Destination path for the converted output. Defaults to
            *input_path* with its last suffix replaced by ``.linkedin.txt``,
            so ``notes.v2.md`` is written to ``notes.v2.linkedin.txt``.
        preserve_links: Passed through to :func:`convert`.
        monospace_code: Passed through to :func:`convert`.

    Returns:
        The path of the written output file.

    Raises:
        FileNotFoundError: If *input_path* does not exist.

    """
    input_path = Path(input_path)
    if not input_path.exists():
        msg = f"Input file not found: {input_path}"
        raise FileNotFoundError(msg)

    output_path = (
        input_path.with_suffix(".linkedin.txt")
        if output_path is None
        else Path(output_path)
    )

    md_text = input_path.read_text(encoding=_ENCODING)
    result = convert(
        md_text,
        preserve_links=preserve_links,
        monospace_code=monospace_code,
    )
    output_path.write_text(result, encoding=_ENCODING)
    return output_path
