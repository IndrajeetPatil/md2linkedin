# hextools

This folder contains the script that renders the `md2linkedin` hex sticker
logo.

## Generating the logo

The sticker artwork is `data.jpeg`, a composition of three Flaticon icons
(Markdown, LinkedIn, and an arrow, all by Freepik). `sticker.py` is a
self-contained [uv script](https://docs.astral.sh/uv/guides/scripts/): its
dependencies are declared inline, and it downloads the Rubik and Aller fonts
on first run. Regenerate the logo with:

```bash
./hextools/sticker.py
```

The logo is written to `docs/assets/logo.png`.

## Icon credits

Icons are sourced from [Flaticon](https://www.flaticon.com/) and made by
[Freepik](https://www.flaticon.com/authors/freepik). Please review and comply
with Flaticon's [license terms](https://www.flaticon.com/license) before
redistributing the icons.
