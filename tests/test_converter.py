"""Tests for md2linkedin._converter — the Markdown conversion pipeline."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import TypedDict

import pytest
from selectolax.lexbor import LexborHTMLParser

import md2linkedin
from md2linkedin._converter import Renderer, convert, convert_file, find_unstyled

_RULE = "━" * 40


class TestConvert:
    # ── emphasis ──────────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param("**hello**", "𝗵𝗲𝗹𝗹𝗼\n", id="bold"),
            pytest.param("__hello__", "𝗵𝗲𝗹𝗹𝗼\n", id="bold_underscores"),
            pytest.param("*hello*", "𝘩𝘦𝘭𝘭𝘰\n", id="italic"),
            pytest.param("_hello_", "𝘩𝘦𝘭𝘭𝘰\n", id="italic_underscores"),
            # Three markers are one bold-italic span, not bold wrapping italic.
            pytest.param("***hello***", "𝙝𝙚𝙡𝙡𝙤\n", id="bold_italic"),
            pytest.param(
                "**bold and *italic* inside**",
                "𝗯𝗼𝗹𝗱 𝗮𝗻𝗱 𝙞𝙩𝙖𝙡𝙞𝙘 𝗶𝗻𝘀𝗶𝗱𝗲\n",
                id="italic_nested_in_bold",
            ),
            pytest.param(
                "**bold** and *italic*",
                "𝗯𝗼𝗹𝗱 and 𝘪𝘵𝘢𝘭𝘪𝘤\n",
                id="bold_and_italic_together",
            ),
            pytest.param("**123**", "𝟭𝟮𝟯\n", id="digits_inside_bold_are_converted"),
            # Underscores inside a word are not emphasis markers.
            pytest.param(
                "some_variable_name",
                "some_variable_name\n",
                id="snake_case_is_not_italicised",
            ),
            pytest.param(
                r"\*not italic\*",
                "*not italic*\n",
                id="escaped_asterisk_is_not_emphasis",
            ),
            pytest.param(
                "price: $10 * 3",
                "price: $10 * 3\n",
                id="unmatched_marker_is_left_alone",
            ),
            # LinkedIn has no strikethrough, so the text is kept and the markers
            # go, rather than being left in the output as punctuation.
            pytest.param(
                "~~strike~~ text",
                "strike text\n",
                id="strikethrough_markers_are_dropped",
            ),
            # LinkedIn has no highlighting either, so ``==`` goes the same way.
            pytest.param(
                "==marked== text",
                "marked text\n",
                id="highlight_markers_are_dropped",
            ),
            pytest.param(
                "==a **b**==",
                "a 𝗯\n",
                id="highlight_keeps_the_styles_inside_it",
            ),
            pytest.param(
                "x == y",
                "x == y\n",
                id="spaced_double_equals_is_not_a_highlight",
            ),
            # Unicode has no styled accented letters, so the styled base letter
            # carries a combining mark; ``ß`` has neither and stays plain.
            pytest.param(
                "**Grüße** *Einbürgerung* ***Ärger*** *mañana*",
                "𝗚𝗿𝘂\u0308ß𝗲 𝘌𝘪𝘯𝘣𝘶\u0308𝘳𝘨𝘦𝘳𝘶𝘯𝘨 𝘼\u0308𝙧𝙜𝙚𝙧 𝘮𝘢𝘯\u0303𝘢𝘯𝘢\n",
                id="accented_letters_keep_the_style",
            ),
        ],
    )
    def test_emphasis(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    # ── headings ──────────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "# Hello",
                f"{_RULE}\n𝗛𝗘𝗟𝗟𝗢\n{_RULE}\n",
                id="heading_h1_is_bold_upper_between_rules",
            ),
            pytest.param(
                "## Sub-section",
                "𝗦𝘂𝗯-𝘀𝗲𝗰𝘁𝗶𝗼𝗻\n",
                id="heading_h2_is_bold_without_a_rule",
            ),
            pytest.param(
                "###### Deep",
                "𝗗𝗲𝗲𝗽\n",
                id="heading_h6_is_bold_without_a_rule",
            ),
            pytest.param(
                "Title\n=====",
                f"{_RULE}\n𝗧𝗜𝗧𝗟𝗘\n{_RULE}\n",
                id="setext_h1_is_a_heading",
            ),
            pytest.param("Title\n-----", "𝗧𝗶𝘁𝗹𝗲\n", id="setext_h2_is_a_heading"),
            pytest.param(
                "# Grüße",
                f"{_RULE}\n𝗚𝗥𝗨\u0308𝗦𝗦𝗘\n{_RULE}\n",
                id="heading_h1_upper_cases_and_styles_accented_letters",
            ),
            pytest.param(
                "## Heading\n\nbody",
                "𝗛𝗲𝗮𝗱𝗶𝗻𝗴\n\nbody\n",
                id="heading_is_separated_from_the_text_below_it",
            ),
        ],
    )
    def test_headings(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    # ── code ──────────────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "use `hello` here",
                "use 𝚑𝚎𝚕𝚕𝚘 here\n",
                id="inline_code_is_monospaced_by_default",
            ),
            pytest.param(
                "```python\nprint('hello')\n```",
                "𝚙𝚛𝚒𝚗𝚝('𝚑𝚎𝚕𝚕𝚘')\n",
                id="fenced_code_is_monospaced_by_default",
            ),
            # Four spaces open a code block, which a regex pipeline read as prose.
            pytest.param(
                "    print(1)",
                "𝚙𝚛𝚒𝚗𝚝(𝟷)\n",
                id="indented_code_block_is_a_code_block",
            ),
            # Only letters and digits are remapped, so the ``**`` survives and
            # nothing inside the span is read as emphasis.
            pytest.param(
                "use `**bold**` here",
                "use **𝚋𝚘𝚕𝚍** here\n",
                id="markdown_inside_code_is_not_converted",
            ),
            pytest.param(
                "`Größe`",
                "𝙶𝚛𝚘\u0308ß𝚎\n",
                id="accented_letters_in_code_are_monospaced",
            ),
        ],
    )
    def test_code(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "use `hello` here",
                "use hello here\n",
                id="inline_code_is_plain_when_monospace_is_off",
            ),
            pytest.param(
                "```python\nprint('hello')\n```",
                "print('hello')\n",
                id="fenced_code_is_plain_when_monospace_is_off",
            ),
            pytest.param(
                "use `**bold**` here",
                "use **bold** here\n",
                id="markdown_inside_plain_code_is_left_alone",
            ),
        ],
    )
    def test_code_with_monospace_off(self, markdown: str, expected: str) -> None:
        assert convert(markdown, monospace_code=False) == expected

    # Unicode has no monospace bold or italic, so code keeps its monospace
    # letters, and its case, inside emphasis, headings and table headers.
    @pytest.mark.parametrize(
        ("markdown", "expected", "expected_plain"),
        [
            pytest.param("**use `uv` now**", "𝘂𝘀𝗲 𝚞𝚟 𝗻𝗼𝘄\n", "𝘂𝘀𝗲 𝘂𝘃 𝗻𝗼𝘄\n", id="bold"),
            pytest.param("*use `uv` now*", "𝘶𝘴𝘦 𝚞𝚟 𝘯𝘰𝘸\n", "𝘶𝘴𝘦 𝘶𝘷 𝘯𝘰𝘸\n", id="italic"),
            pytest.param("***`code`***", "𝚌𝚘𝚍𝚎\n", "𝙘𝙤𝙙𝙚\n", id="bold_italic"),
            pytest.param(
                "# Why `Any`?",
                f"{_RULE}\n𝗪𝗛𝗬 𝙰𝚗𝚢?\n{_RULE}\n",
                f"{_RULE}\n𝗪𝗛𝗬 𝗔𝗡𝗬?\n{_RULE}\n",
                id="h1_keeps_the_case_of_code",
            ),
            pytest.param("## Why `Any`?", "𝗪𝗵𝘆 𝙰𝚗𝚢?\n", "𝗪𝗵𝘆 𝗔𝗻𝘆?\n", id="h2"),
            pytest.param("### Why `Any`?", "𝗪𝗵𝘆 𝙰𝚗𝚢?\n", "𝗪𝗵𝘆 𝗔𝗻𝘆?\n", id="h3"),
            pytest.param("#### Why `Any`?", "𝗪𝗵𝘆 𝙰𝚗𝚢?\n", "𝗪𝗵𝘆 𝗔𝗻𝘆?\n", id="h4"),
            pytest.param("##### Why `Any`?", "𝗪𝗵𝘆 𝙰𝚗𝚢?\n", "𝗪𝗵𝘆 𝗔𝗻𝘆?\n", id="h5"),
            pytest.param("###### Why `Any`?", "𝗪𝗵𝘆 𝙰𝚗𝚢?\n", "𝗪𝗵𝘆 𝗔𝗻𝘆?\n", id="h6"),
            pytest.param(
                "- **Item `x`**: desc",
                "• 𝗜𝘁𝗲𝗺 𝚡: desc\n",
                "• 𝗜𝘁𝗲𝗺 𝘅: desc\n",
                id="bold_in_list_item",
            ),
            pytest.param(
                "| `a` | b |\n| --- | --- |\n| 1 | 2 |",
                "𝚊 | 𝗯\n1 | 2\n",
                "𝗮 | 𝗯\n1 | 2\n",
                id="table_header_cell",
            ),
        ],
    )
    def test_code_inside_styled_text(
        self,
        markdown: str,
        expected: str,
        expected_plain: str,
    ) -> None:
        assert convert(markdown) == expected
        assert convert(markdown, monospace_code=False) == expected_plain

    # ── links and images ──────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "[GitHub](https://github.com)",
                "GitHub\n",
                id="link_is_reduced_to_its_text",
            ),
            pytest.param(
                "**[bold link](https://x.com)**",
                "𝗯𝗼𝗹𝗱 𝗹𝗶𝗻𝗸\n",
                id="styled_link_text_is_converted",
            ),
            # Writing nothing must not look like writing a line without newlines,
            # or the paragraph after it would gain a blank line.
            pytest.param(
                "a\n\n[](https://example.com)\n\nb",
                "a\n\nb\n",
                id="a_link_with_no_text_leaves_the_spacing_alone",
            ),
            pytest.param(
                "<https://example.com>",
                "https://example.com\n",
                id="autolink_is_reduced_to_the_url",
            ),
            # The definition is consumed by the parser instead of being left in
            # the output as text.
            pytest.param(
                "[text][ref]\n\n[ref]: https://example.com",
                "text\n",
                id="reference_style_link_is_resolved",
            ),
            pytest.param(
                "![Logo](logo.png)",
                "Logo\n",
                id="image_is_reduced_to_its_alt_text",
            ),
            pytest.param(
                "![](logo.png)",
                "\n",
                id="image_without_alt_text_renders_nothing",
            ),
            # Markdown images always carry ``alt``; raw HTML need not.
            pytest.param(
                'a <img src="logo.png"> b',
                "a  b\n",
                id="raw_html_image_without_an_alt_attribute_renders_nothing",
            ),
        ],
    )
    def test_links_and_images(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "[GitHub](https://github.com)",
                "[GitHub](https://github.com)\n",
                id="link_is_kept_whole_when_preserved",
            ),
            pytest.param(
                '[GitHub](https://github.com "Home")',
                '[GitHub](https://github.com "Home")\n',
                id="link_title_is_kept_when_preserved",
            ),
            pytest.param(
                "[**bold** and plain](https://x.com)",
                "[𝗯𝗼𝗹𝗱 and plain](https://x.com)\n",
                id="link_text_in_several_styles_is_joined_seamlessly",
            ),
            # Only raw HTML can spell an anchor with no ``href`` at all.
            pytest.param(
                "<a>text</a>",
                "[text]()\n",
                id="a_link_without_a_url_is_preserved_with_an_empty_target",
            ),
            pytest.param(
                "<https://example.com>",
                "<https://example.com>\n",
                id="autolink_keeps_its_brackets_when_preserved",
            ),
            # The autolink extension turns a bare URL into a link, so preserving
            # links spells it as an autolink rather than as ``[url](url)``.
            pytest.param(
                "see https://example.com",
                "see <https://example.com>\n",
                id="bare_url_is_a_link",
            ),
        ],
    )
    def test_links_when_preserved(self, markdown: str, expected: str) -> None:
        assert convert(markdown, preserve_links=True) == expected

    # ── lists ─────────────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "- item one\n- item two",
                "• item one\n• item two\n",
                id="bullet_list",
            ),
            pytest.param(
                "- a\n  - b\n    - c\n      - d",
                "• a\n  ‣ b\n    ◦ c\n      ▪ d\n",
                id="nested_bullets_get_their_own_marker_per_level",
            ),
            pytest.param(
                "- a\n  - b\n    - c\n      - d\n        - e",
                "• a\n  ‣ b\n    ◦ c\n      ▪ d\n        ▪ e\n",
                id="bullets_past_the_fourth_level_reuse_the_last_marker",
            ),
            # Depth comes from the parsed tree, not from the indentation width.
            pytest.param(
                "- a\n    - b",
                "• a\n  ‣ b\n",
                id="four_space_indentation_nests_like_two",
            ),
            # Markdown allows a top-level item up to three leading spaces.
            pytest.param(
                "- a\n - b",
                "• a\n• b\n",
                id="one_extra_space_is_not_a_nesting_level",
            ),
            pytest.param(
                "1. a\n2. b",
                "1. a\n2. b\n",
                id="ordered_list_keeps_its_numbers",
            ),
            pytest.param(
                "5. five\n6. six",
                "5. five\n6. six\n",
                id="ordered_list_starts_where_its_first_item_says",
            ),
            # The second item is numbered by the renderer's counter, not by the
            # source, so a mis-numbered list comes out in order.
            pytest.param(
                "3. three\n3. four",
                "3. three\n4. four\n",
                id="ordered_list_renumbers_from_its_start",
            ),
            pytest.param(
                "1. parent\n   - child",
                "1. parent\n   ‣ child\n",
                id="bullets_nested_under_an_ordered_item_align_under_its_text",
            ),
            pytest.param(
                "1. a\n   1. b",
                "1. a\n   1. b\n",
                id="ordered_list_nested_under_an_ordered_item",
            ),
            pytest.param(
                "- a\n\n  more",
                "• a\n\n  more\n",
                id="a_continuation_paragraph_stays_inside_its_item",
            ),
            pytest.param(
                "- first line\n  second line",
                "• first line\n  second line\n",
                id="a_wrapped_line_stays_inside_its_item",
            ),
            pytest.param(
                "- item\n\n  ```\n  a = 1\n  b = 2\n  ```",
                "• item\n\n  𝚊 = 𝟷\n  𝚋 = 𝟸\n",
                id="a_code_block_inside_an_item_stays_inside_it",
            ),
            pytest.param(
                "- a\n\n- b",
                "• a\n\n• b\n",
                id="a_loose_list_keeps_the_blank_lines_between_its_items",
            ),
            # Only the newlines an item ends in decide the gap to the next one;
            # the letters before them are content like any other.
            pytest.param(
                "- LaTeX\n\n- Typst",
                "• LaTeX\n\n• Typst\n",
                id="a_loose_item_is_spaced_by_its_newlines_not_its_last_character",
            ),
            pytest.param(
                "<ul><li><p>note </p></li><li><p>next</p></li></ul>",
                "• note\n\n• next\n",
                id="a_trailing_space_inside_an_item_does_not_widen_the_gap",
            ),
            # The marker is alone on its line, without trailing blank space.
            pytest.param(
                "-\n  - b",
                "•\n  ‣ b\n",
                id="an_item_holding_only_a_nested_list_leaves_its_marker_bare",
            ),
            pytest.param(
                "intro\n\n- a\n\nend",
                "intro\n\n• a\n\nend\n",
                id="list_is_separated_from_the_text_around_it",
            ),
            pytest.param(
                "# Heading\n\n- first\n  - sub\n- second",
                f"{_RULE}\n𝗛𝗘𝗔𝗗𝗜𝗡𝗚\n{_RULE}\n\n• first\n  ‣ sub\n• second\n",
                id="a_bullet_after_a_heading_is_a_list",
            ),
            # Indented, the block is content of the item above rather than a block
            # of its own, so the list continues and ``c`` stays ``b``'s sibling.
            pytest.param(
                "- a\n    - b\n    ```\n    code\n    ```\n    - c",
                "• a\n  ‣ b\n\n  𝚌𝚘𝚍𝚎\n\n  ‣ c\n",
                id="an_indented_fenced_block_keeps_the_list_open",
            ),
            # An inline span is ordinary paragraph content, so the paragraph it
            # sits in carries on the item above it.
            pytest.param(
                "- a\n    - b\n`code` continues\n    - c",
                "• a\n  ‣ b\n    𝚌𝚘𝚍𝚎 continues\n  ‣ c\n",
                id="inline_code_keeps_the_list_open",
            ),
            # There is no paragraph above the marker for it to interrupt, so its
            # number does not have to be one.
            pytest.param(
                "```\ncode\n```\n2. parent\n    - child",
                "𝚌𝚘𝚍𝚎\n\n2. parent\n   ‣ child\n",
                id="an_ordered_marker_after_a_fenced_block_starts_a_list",
            ),
            # Only ``1.`` may interrupt a paragraph, so ``2.`` here is text and
            # the bullet below it nests under ``outer`` instead.
            pytest.param(
                "- outer\n  `code` paragraph\n  2. prose\n    - child",
                "• outer\n  𝚌𝚘𝚍𝚎 paragraph\n  2. prose\n  ‣ child\n",
                id="an_ordered_marker_inside_a_paragraph_is_prose",
            ),
            pytest.param(
                "## Heading\n2. parent\n    - child",
                "𝗛𝗲𝗮𝗱𝗶𝗻𝗴\n\n2. parent\n   ‣ child\n",
                id="an_ordered_marker_after_a_heading_starts_a_list",
            ),
            # A marker of a different kind ends the list above it, so ``2. y`` is
            # a list of its own rather than an item or prose.
            pytest.param(
                "- x\n2. y",
                "• x\n\n2. y\n",
                id="an_ordered_marker_beside_a_bullet_starts_a_second_list",
            ),
            pytest.param(
                "1. x\n2) y",
                "1. x\n\n2. y\n",
                id="a_different_ordered_delimiter_starts_a_second_list",
            ),
        ],
    )
    def test_lists(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    # ── tables ────────────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "| Lang | Users |\n|---|---|\n| Python | 10 |\n| Rust | 5 |",
                "𝗟𝗮𝗻𝗴 | 𝗨𝘀𝗲𝗿𝘀\nPython | 10\nRust | 5\n",
                id="table_header_is_bold_and_cells_are_separated",
            ),
            pytest.param(
                "| col |\n|---|\n| cell |",
                "𝗰𝗼𝗹\ncell\n",
                id="a_single_column_table_needs_no_separator",
            ),
            pytest.param(
                "| a |\n|---|\n| `code` |",
                "𝗮\n𝚌𝚘𝚍𝚎\n",
                id="table_cells_keep_their_own_formatting",
            ),
            pytest.param(
                "intro\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nend",
                "intro\n\n𝗮 | 𝗯\n1 | 2\n\nend\n",
                id="table_is_separated_from_the_text_around_it",
            ),
            pytest.param(
                "<table>\n<tr>\n<td>a</td>\n<td>b</td>\n</tr>\n</table>",
                "a | b\n",
                id="raw_html_table_ignores_the_whitespace_between_its_cells",
            ),
        ],
    )
    def test_tables(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    # ── blockquotes, breaks and raw HTML ──────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "> quoted text",
                "quoted text\n",
                id="blockquote_loses_its_marker",
            ),
            # A regex pipeline stripped one level and left the other behind.
            pytest.param(
                ">> inner",
                "inner\n",
                id="nested_blockquote_loses_every_level",
            ),
            pytest.param(
                "before\n\n---\n\nafter",
                "before\n\nafter\n",
                id="thematic_break_is_dropped",
            ),
            # Spaced out, the line is still a break rather than a bullet holding
            # the remaining markers.
            pytest.param(
                "before\n\n* * *\n\nafter",
                "before\n\nafter\n",
                id="spaced_thematic_break_is_dropped",
            ),
            pytest.param(
                "before\n\n_ _ _\n\nafter",
                "before\n\nafter\n",
                id="spaced_underscore_break_is_dropped",
            ),
            pytest.param(
                "* * *\n\n**bold**",
                "𝗯𝗼𝗹𝗱\n",
                id="emphasis_after_a_break_still_converts",
            ),
            pytest.param(
                "* * *",
                "\n",
                id="a_document_of_nothing_but_a_break_renders_nothing",
            ),
            pytest.param(
                "_ _ _",
                "\n",
                id="a_document_of_nothing_but_an_underscore_break_renders_nothing",
            ),
            pytest.param(
                "Line 1  \nLine 2",
                "Line 1\nLine 2\n",
                id="hard_break_becomes_a_newline",
            ),
        ],
    )
    def test_blockquotes_and_breaks(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param(
                "line1<br>line2",
                "line1\nline2\n",
                id="html_break_becomes_a_newline",
            ),
            pytest.param(
                '<span class="x">hello</span>',
                "hello\n",
                id="html_tags_are_stripped_and_their_text_kept",
            ),
            pytest.param(
                '**<span style="color: black">Dr. Patil</span>**',
                "𝗗𝗿. 𝗣𝗮𝘁𝗶𝗹\n",
                id="html_inside_emphasis_is_stripped",
            ),
            # Raw HTML is read for its text, and a script holds none.
            pytest.param(
                "<script>alert(1)</script>ok",
                "ok\n",
                id="script_content_is_dropped",
            ),
            pytest.param(
                "<style>p{color:red}</style>ok",
                "ok\n",
                id="style_content_is_dropped",
            ),
            pytest.param(
                "text <!-- hidden --> more",
                "text  more\n",
                id="html_comment_is_dropped",
            ),
            pytest.param("a &gt; b", "a > b\n", id="html_entities_are_decoded"),
            # Without a list around it there is nothing for the item to be part
            # of, so its content gets a line rather than a marker.
            pytest.param(
                "<li>x</li>",
                "x\n",
                id="stray_html_list_item_is_not_a_bullet",
            ),
            pytest.param(
                '<ol start="oops"><li>x</li></ol>',
                "1. x\n",
                id="unreadable_html_list_start_falls_back_to_one",
            ),
            pytest.param(
                '<ol start="7"><li>x</li></ol>',
                "7. x\n",
                id="html_list_start_is_honoured",
            ),
        ],
    )
    def test_raw_html(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    # ── whitespace ────────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param("", "", id="empty_string_converts_to_nothing"),
            pytest.param("   \n  ", "", id="whitespace_only_input_converts_to_nothing"),
            pytest.param("hello", "hello\n", id="output_ends_in_exactly_one_newline"),
            pytest.param(
                "a\n\n\n\n\n\n\nb",
                "a\n\nb\n",
                id="blank_lines_between_paragraphs_are_collapsed",
            ),
            # Exactly three newlines: the block boundaries never emit more than
            # two, so raw HTML is the only source of a longer run.
            pytest.param(
                "<div>a\n\n\nb</div>",
                "a\n\nb\n",
                id="blank_lines_inside_raw_html_are_collapsed",
            ),
            pytest.param(
                "**hello**\r\n*world*",
                "𝗵𝗲𝗹𝗹𝗼\n𝘸𝘰𝘳𝘭𝘥\n",
                id="windows_line_endings_are_normalised",
            ),
        ],
    )
    def test_whitespace(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected

    def test_no_line_ends_in_blank_space(self) -> None:
        result = convert("- a\n\n  more\n\n-\n  - b\n\n| x |\n|---|\n| y |")
        assert not re.search(r"[ \t]\n", result)

    # ── passthrough ───────────────────────────────────────────────────────────

    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param("**Hello** 🎉", "𝗛𝗲𝗹𝗹𝗼 🎉\n", id="emoji_passes_through"),
            pytest.param(
                "**café** résumé",
                "𝗰𝗮𝗳𝗲\u0301 résumé\n",
                id="unstyled_accented_characters_pass_through",
            ),
            pytest.param("**Ωμέγα**", "𝝮𝝻𝝴\u0301𝝲𝝰\n", id="greek_is_styled"),
            pytest.param(
                "**देवनागरी** *日本語* ***한국어***",
                "देवनागरी 日本語 한국어\n",
                id="scripts_without_styled_forms_pass_through",
            ),
        ],
    )
    def test_passthrough(self, markdown: str, expected: str) -> None:
        assert convert(markdown) == expected


# ── Renderer ──────────────────────────────────────────────────────────────────


def _render(html: str) -> str:
    return Renderer(preserve_links=False, monospace_code=True).render(
        LexborHTMLParser(html).root,
    )


class TestRenderer:
    def test_an_absent_tree_renders_nothing(self) -> None:
        # ``LexborHTMLParser.root`` is optional, so the renderer has to cope with it.
        assert not Renderer(preserve_links=False, monospace_code=True).render(None)

    def test_a_block_is_padded_on_both_sides(self) -> None:
        # The renderer surrounds every block with blank lines and leaves the
        # document edges to ``convert``, which strips them.
        assert _render("<p>a</p>") == "\n\na\n\n"

    def test_consecutive_blocks_share_one_blank_line(self) -> None:
        assert _render("<p>a</p><p>b</p>") == "\n\na\n\nb\n\n"


# ── convert_file ──────────────────────────────────────────────────────────────


def _write_markdown(tmp_path: Path, text: str) -> Path:
    src = tmp_path / "test.md"
    src.write_text(text, encoding="utf-8")
    return src


class _ConvertFileOptions(TypedDict, total=False):
    preserve_links: bool  # unref: ignore[unused-attribute]
    monospace_code: bool  # unref: ignore[unused-attribute]


class TestConvertFile:
    @pytest.mark.parametrize(
        ("markdown", "options", "expected"),
        [
            pytest.param("**bold** text", {}, "𝗯𝗼𝗹𝗱 text\n", id="basic_conversion"),
            # ``preserve_links`` defaults to False: links are reduced to their
            # display text unless the caller opts in.
            pytest.param(
                "[GitHub](https://github.com)",
                {},
                "GitHub\n",
                id="links_are_stripped_by_default",
            ),
            pytest.param(
                "[GitHub](https://github.com)",
                {"preserve_links": True},
                "[GitHub](https://github.com)\n",
                id="preserve_links_is_forwarded",
            ),
            pytest.param(
                "use `hello` here",
                {},
                "use 𝚑𝚎𝚕𝚕𝚘 here\n",
                id="code_is_monospaced_by_default",
            ),
            pytest.param(
                "use `hello` here",
                {"monospace_code": False},
                "use hello here\n",
                id="monospace_code_is_forwarded",
            ),
            pytest.param(
                "**café** résumé 🎉",
                {},
                "𝗰𝗮𝗳𝗲\u0301 résumé 🎉\n",
                id="output_is_utf8",
            ),
        ],
    )
    def test_writes_the_converted_text(
        self,
        tmp_path: Path,
        markdown: str,
        options: _ConvertFileOptions,
        expected: str,
    ) -> None:
        src = _write_markdown(tmp_path, markdown)
        out = convert_file(src, **options)
        assert out.read_text(encoding="utf-8") == expected

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("README.md", "README.linkedin.txt"),
            # Only the last suffix is replaced; inner ones are part of the name,
            # so siblings such as ``notes.v1.md`` never share an output file.
            ("notes.v2.md", "notes.v2.linkedin.txt"),
            ("post.draft.final.md", "post.draft.final.linkedin.txt"),
            ("notes", "notes.linkedin.txt"),
            # A leading dot starts the name rather than a suffix.
            (".post.md", ".post.linkedin.txt"),
        ],
    )
    def test_default_output_path(
        self,
        tmp_path: Path,
        name: str,
        expected: str,
    ) -> None:
        src = tmp_path / name
        src.write_text("hello", encoding="utf-8")
        # Comparing with a ``Path`` also pins the return type, since a ``str``
        # never equals one.
        assert convert_file(src) == tmp_path / expected

    def test_explicit_output_path(self, tmp_path: Path) -> None:
        src = _write_markdown(tmp_path, "hello")
        dst = tmp_path / "output.txt"
        out = convert_file(src, dst)
        assert out == dst
        assert dst.read_text(encoding="utf-8") == "hello\n"

    def test_string_path_accepted(self, tmp_path: Path) -> None:
        src = _write_markdown(tmp_path, "hello")
        out = convert_file(str(src))
        assert out == tmp_path / "test.linkedin.txt"
        assert out.read_text(encoding="utf-8") == "hello\n"

    def test_file_not_found_raises(self, tmp_path: Path) -> None:
        missing = tmp_path / "nonexistent.md"
        # The error message must name the missing path so that users can
        # diagnose the failure; mutmut mutates the f-string body to `None`.
        # `re.escape` is required so Windows path separators aren't treated
        # as regex escapes.
        with pytest.raises(
            FileNotFoundError,
            match=re.escape(f"Input file not found: {missing}"),
        ):
            convert_file(missing)

    def test_reads_and_writes_with_explicit_utf8_encoding(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Guard against a mutation that flips ``encoding=_ENCODING`` on
        # ``read_text`` or ``write_text`` to ``encoding=None`` or drops the
        # keyword argument entirely. Both variants are indistinguishable on
        # Linux/macOS at runtime (the default locale is already UTF-8), so
        # spies record the argument explicitly.
        src = _write_markdown(tmp_path, "hello")
        calls: list[tuple[str, Path, str | None]] = []
        read_text = Path.read_text
        write_text = Path.write_text

        def spy_read_text(self: Path, *, encoding: str | None = None) -> str:
            calls.append(("read", self, encoding))
            return read_text(self, encoding=encoding)

        def spy_write_text(
            self: Path,
            data: str,
            *,
            encoding: str | None = None,
        ) -> int:
            calls.append(("write", self, encoding))
            return write_text(self, data, encoding=encoding)

        monkeypatch.setattr(Path, "read_text", spy_read_text)
        monkeypatch.setattr(Path, "write_text", spy_write_text)
        out = convert_file(src)

        # A mutation to ``None``, or dropping the argument (which then
        # defaults to ``None``), fails here.
        assert calls == [("read", src, "utf-8"), ("write", out, "utf-8")]
        assert read_text(out, encoding="utf-8") == "hello\n"


@pytest.mark.skipif(
    sys.version_info < (3, 15),
    reason="lazy imports (PEP 810) need Python 3.15+",
)
def test_parser_extensions_load_on_first_conversion() -> None:
    # A fresh interpreter, since this test session has loaded them already.
    code = """
import sys
import md2linkedin
loaded = lambda: [name in sys.modules for name in ("comrak", "selectolax.lexbor")]
print(loaded())
md2linkedin.convert("**hi**")
print(loaded())
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        check=True,
        text=True,
    )
    assert result.stdout.splitlines() == ["[False, False]", "[True, True]"]


# ── find_unstyled ─────────────────────────────────────────────────────────────


class TestFindUnstyled:
    @pytest.mark.parametrize(
        ("markdown", "expected"),
        [
            pytest.param("**देवनागरी** (Devanagari)", ["देवनागरी"], id="devanagari"),
            pytest.param("*日本語* ***한국어***", ["日本語", "한국어"], id="cjk"),
            pytest.param("**«Привет»,** **Привет**", ["Привет"], id="trimmed-unique"),
            pytest.param("**Grüße**", ["Grüße"], id="sharp-s"),
            # H1 capitals turn ``ß`` into ``SS``, which has a styled form.
            pytest.param("# Grüße", [], id="sharp-s-in-h1"),
            pytest.param("## Привет", ["Привет"], id="heading"),
            pytest.param("| Привет |\n|---|\n| Привет |", ["Привет"], id="table-head"),
            pytest.param("**Ωμέγα** `Ωμέγα`", ["Ωμέγα"], id="greek-in-code-only"),
            pytest.param("**café** 🎉 **🎉 1.5**", [], id="styleable"),
            pytest.param("**При<span>вет</span>**", ["Привет"], id="split-by-markup"),
            pytest.param("**При**вет Привет", ["Привет"], id="partly-styled"),
            pytest.param("**𝗛𝗲𝗹𝗹𝗼 ℎ**", [], id="already-styled"),
            # comrak turns NUL into U+FFFD, so it can never pass for the mark.
            pytest.param("**Hello\0**", [], id="nul-in-source"),
            pytest.param("**«««Привет»»»**", ["Привет"], id="many-quotes"),
            pytest.param("**+Привет€**", ["Привет"], id="symbols"),
            pytest.param("<strong>x<em>При</em></strong>", ["xПри"], id="ascii-part"),
            pytest.param("**[Привет](https://example.com)**", ["Привет"], id="link"),
            pytest.param("देवनागरी `code`", [], id="plain-text-is-not-styled"),
            pytest.param(" \n", [], id="blank"),
        ],
    )
    def test_finds_words(self, markdown: str, expected: list[str]) -> None:
        assert find_unstyled(markdown) == expected

    def test_renderer_styles_unless_marking(self) -> None:
        # ``convert`` relies on the renderer styling by default.
        assert _render("<strong>Привет é</strong>") == "Привет 𝗲\u0301"

    def test_plain_code_is_not_listed(self) -> None:
        assert find_unstyled("`Привет`", monospace_code=False) == []

    def test_is_public(self) -> None:
        assert md2linkedin.find_unstyled is find_unstyled
