# Ta'am HaDaf

**Live: https://dzkalman.github.io/taam-hadaf/**

A feel for every page of the Babylonian Talmud, drawn from what is measurably on the page.
Proof of concept: tractate Berakhot (63 pages).

## How a page becomes a picture

- **Shape**: the page's theme decides what its passages become (night is a constellation, fruit a tree,
  the dead a row of standing stones, wine a cup filling; 18 forms in all). In a run of pages on one topic,
  the shape comes from the first theme not used by the two pages before, and the shared theme stays as
  the colour wash and a faint echo.
- **Strokes**: each stroke is one passage in reading order, as long as it is wordy. Zigzag for argument,
  ruled lines for law, a winding path for story, motes for lore, a solid bar for Mishnah.
- **Stars**: every verse of Scripture quoted (Torah, Prophets, Writings in different tints).
- **Word**: the Hebrew or Aramaic word the page uses far more than any other page, set large behind.
- **Sound**: each theme holds a fixed note, so a page is a chord.

Themes and stroke types are keyword counts, so they are close rather than exact.

## Files

- `build.py` fetches each amud from Sefaria (text and cross-references), measures it, and writes
  `data/<tractate>.json`. Run `python3 build.py [Tractate] [--cache DIR]`. To add a tractate, add its
  page range and chapter starts to `TRACTATES`.
- `index.html` is the app. It loads `data/berakhot.json`, so serve the folder over HTTP
  (`python3 -m http.server`) rather than opening the file directly.

- `make_site.py` writes `docs/`, the standalone copy GitHub Pages serves. Run it after changing
  `index.html` or the data, then commit.

Text data comes from the William Davidson Talmud on [Sefaria](https://www.sefaria.org).
