# md2linkedin <img src="https://raw.githubusercontent.com/IndrajeetPatil/md2linkedin/main/docs/assets/logo.png" align="right" width="240" />

[![PyPI
version](https://img.shields.io/pypi/v/md2linkedin.png)](https://pypi.org/project/md2linkedin/)
![Python versions](https://img.shields.io/pypi/pyversions/md2linkedin.png)

`md2linkedin` converts Markdown text to LinkedIn-compatible plain text by
replacing bold, italic, and bold-italic markers with Unicode Mathematical
Sans-Serif characters. This preserves visual formatting when pasting into
platforms like LinkedIn that do not support Markdown natively.

## Use it in your browser

Just want to write a post? The
[LinkedIn post formatter](https://www.indrapatil.com/linkedin-post-formatter/)
runs `md2linkedin` in your browser, with nothing to install. Format your post
with a toolbar (bold, italics, headings, lists, and code), watch the LinkedIn
version update as you type, and copy it with one click. Your text never leaves
your device.

[![The LinkedIn post formatter: a post with a heading, bold, italics, lists, and inline code in the editor on the left, and its LinkedIn-ready Unicode text on the right](https://raw.githubusercontent.com/IndrajeetPatil/md2linkedin/main/docs/assets/web-app.webp)](https://www.indrapatil.com/linkedin-post-formatter/)

Install the package when you want to convert Markdown files, script the
conversion, or call it from Python.

## Installation

```bash
uv add md2linkedin
```

> **Tip:** Run the CLI without installing it through
> [`uvx`](https://docs.astral.sh/uv/guides/tools/): `uvx md2linkedin post.md`.
> Every CLI example below works the same way.

## Usage

### Python API

```python
# @pyodide
from md2linkedin import convert

md = """
# Exciting News

I'm thrilled to share that **we just launched** a new product!

Key highlights:

- **Performance**: *3x faster* than the previous version
- **Reliability**: ***zero downtime*** deployments
- **Developer UX**: clean, intuitive API

Check it out and let me know what you think.
"""

print(convert(md))
```

<!--pytest-codeblocks:expected-output-->

```text
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
𝗘𝗫𝗖𝗜𝗧𝗜𝗡𝗚 𝗡𝗘𝗪𝗦
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

I'm thrilled to share that 𝘄𝗲 𝗷𝘂𝘀𝘁 𝗹𝗮𝘂𝗻𝗰𝗵𝗲𝗱 a new product!

Key highlights:

• 𝗣𝗲𝗿𝗳𝗼𝗿𝗺𝗮𝗻𝗰𝗲: 3𝘹 𝘧𝘢𝘴𝘵𝘦𝘳 than the previous version
• 𝗥𝗲𝗹𝗶𝗮𝗯𝗶𝗹𝗶𝘁𝘆: 𝙯𝙚𝙧𝙤 𝙙𝙤𝙬𝙣𝙩𝙞𝙢𝙚 deployments
• 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗨𝗫: clean, intuitive API

Check it out and let me know what you think.
```

### CLI

```bash
# Convert a Markdown file (output: post.linkedin.txt)
md2linkedin post.md

# Specify output path
md2linkedin post.md -o linkedin_post.txt

# Pipe from stdin
echo "**Hello**, *world*!" | md2linkedin

# Keep link URLs in the output
md2linkedin post.md --preserve-links

# Disable monospace code rendering
md2linkedin post.md --no-monospace-code
```

## Key Features

- **Bold**: `**text**` or `__text__` → Unicode Sans-Serif Bold (𝗯𝗼𝗹𝗱)
- **Italic**: `*text*` or `_text_` → Unicode Sans-Serif Italic (𝘪𝘵𝘢𝘭𝘪𝘤)
- **Bold-italic**: `***text***` or `___text___` → Unicode Sans-Serif Bold Italic (𝙗𝙤𝙡𝙙-𝙞𝙩𝙖𝙡𝙞𝙘)
- **Headers**: `#`/`##`/etc. styled with bold Unicode; H1 is also uppercased between `━` borders
- **Code spans and blocks**: backticks, fences and indent stripped; content rendered in Unicode Monospace (𝚌𝚘𝚍𝚎) by default, or kept plain with `--no-monospace-code`
- **Links**: stripped to display text by default; `--preserve-links` retains URLs
- **Images**: replaced by alt text
- **Bullet lists**: `-`/`*`/`+` → `•`; nested items get one marker per level (`‣`, `◦`, `▪`)
- **Ordered lists**: numbered in sequence from the list's first number (`1.`, `1.` → `1.`, `2.`)
- **Tables**: header row in bold, cells joined by ` | `
- **Strikethrough and highlight**: `~~text~~` and `==text==` → `text`, markers dropped
- **Blockquotes**: leading `>` stripped at every level of nesting
- **HTML spans**: unwrapped, inner text preserved
- **HTML entities**: decoded (`&amp;` → `&`, etc.)
- **Backslash escapes**: resolved (`\*` → `*`)
- **Windows line endings**: normalised automatically
- **Accented letters**: styled like the letters around them (`**Grüße**` → 𝗚𝗿𝘂̈ß𝗲); `ß`, `ł` and other letters with no ASCII base stay plain
- **Greek**: bold and bold-italic in sans-serif (`**Ωμέγα**` → 𝝮𝝻𝝴́𝝲𝝰), italic in serif, the closest Unicode has; code stays plain
- **Emojis & other scripts**: pass through unchanged — no accidental corruption

## Limitations

Styling relies on Unicode Mathematical Alphanumeric Symbols, which has trade-offs:

- **Other scripts**: Unicode has styled letters only for Latin, Greek, and digits, so text in every other script (Cyrillic, Arabic, Hebrew, Devanagari and other Indic scripts, Thai, Chinese, Japanese, Korean, …) stays plain inside bold, italic, headings, and code. md2linkedin cannot fix this: the characters it would need do not exist, and LinkedIn posts have no other way to carry formatting. `find_unstyled()` lists the affected words so you can warn about them. See [Scripts without styled letters](https://www.indrapatil.com/md2linkedin/advanced/#scripts-without-styled-letters).
- **Code blocks**: LinkedIn's proportional font does not keep monospace Unicode characters fixed-width, so indentation and column alignment often break.
- **Tables**: for the same reason, flattened table columns do not line up; rewrite wide tables as lists.
- **Accessibility**: screen readers often spell out each styled character (e.g. "mathematical sans-serif bold b") instead of reading whole words.
- **Searchability**: LinkedIn search may not index styled text, so people searching for those keywords might not find your post.
- **Markdown extensions**: only CommonMark plus tables, strikethrough, autolinks and `==highlight==` are read. Task-list checkboxes stay as literal `[ ]`/`[x]` and footnotes are flattened (`text[^1]` → `text^1`); see [What Gets Transformed](https://www.indrapatil.com/md2linkedin/advanced/#what-gets-transformed-and-what-doesnt).

## See Also

- [Documentation](https://www.indrapatil.com/md2linkedin/) — advanced usage, the full conversion table, and the API reference.

## License

This project is licensed under the MIT License.

## Code of Conduct

Please note that the md2linkedin project is released with a
[Contributor Code of Conduct](https://www.contributor-covenant.org/version/3/0/code_of_conduct/).
By contributing to this project, you agree to abide by its terms.

## Acknowledgements

Hex sticker fonts are `Rubik` and `Aller`. Icons are sourced from
[Flaticon](https://www.flaticon.com/):

- Markdown icon by [Freepik](https://www.flaticon.com/authors/freepik)
- LinkedIn icon by [Freepik](https://www.flaticon.com/authors/freepik)
- Arrow/conversion icon by [Freepik](https://www.flaticon.com/authors/freepik)
