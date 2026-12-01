#!/usr/bin/env python3
"""Write docs/ — the standalone site GitHub Pages serves.

index.html is authored as a page fragment (no doctype/head); this wraps it in a full
document and copies the data beside it. Run after changing index.html or data/.
"""
import os, shutil

here = os.path.dirname(os.path.abspath(__file__))
HEAD = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        '<meta name="description" content="A feel for every page of the Babylonian Talmud, drawn from what is on the page.">\n'
        '<style>:root{padding:env(safe-area-inset-top,0px) 0 env(safe-area-inset-bottom,0px);box-sizing:border-box}'
        'body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n</head>\n<body>\n')
os.makedirs(os.path.join(here, "docs", "data"), exist_ok=True)
with open(os.path.join(here, "index.html"), encoding="utf-8") as f:
    body = f.read()
with open(os.path.join(here, "docs", "index.html"), "w", encoding="utf-8") as f:
    f.write(HEAD + body + "\n</body>\n</html>\n")
for name in os.listdir(os.path.join(here, "data")):
    if name.endswith(".json"):
        shutil.copy(os.path.join(here, "data", name), os.path.join(here, "docs", "data", name))
open(os.path.join(here, "docs", ".nojekyll"), "w").close()
print("wrote docs/")
