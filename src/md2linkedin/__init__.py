"""md2linkedin — Convert Markdown to LinkedIn-friendly Unicode text.

The package exposes two main entry points:

* :func:`convert` — convert a Markdown *string* in memory.
* :func:`convert_file` — read a ``.md`` file, convert it, and write a
  ``.linkedin.txt`` output file.

:func:`find_unstyled` lists the styled words whose letters Unicode cannot
style, such as words in Devanagari or Chinese.

Lower-level Unicode mapping utilities (:func:`to_sans_bold`,
:func:`to_sans_italic`, :func:`to_sans_bold_italic`, :func:`to_monospace`,
:func:`apply_style`) are also public for programmatic use.
"""

from __future__ import annotations

from importlib.metadata import version

from md2linkedin._converter import convert, convert_file, find_unstyled
from md2linkedin._unicode import (
    apply_style,
    to_monospace,
    to_sans_bold,
    to_sans_bold_italic,
    to_sans_italic,
)

__version__: str = version("md2linkedin")

__all__ = [
    "__version__",
    "apply_style",
    "convert",
    "convert_file",
    "find_unstyled",
    "to_monospace",
    "to_sans_bold",
    "to_sans_bold_italic",
    "to_sans_italic",
]
