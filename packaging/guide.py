"""Build a self-contained offline installation guide for the release."""
import base64
from html import escape
from pathlib import Path
import sys

import markdown

root = Path(__file__).resolve().parents[1]
content = markdown.markdown((root / "INSTALL.md").read_text(), extensions=["tables", "toc"])
for photo in ("spacemouse-pro-top.jpg", "spacemouse-pro-base.jpg"):
    path = "docs/" + photo
    data = base64.b64encode((root / path).read_bytes()).decode()
    content = content.replace('src="' + path + '"', 'src="data:image/jpeg;base64,' + data + '"')
content = content.replace('href="LICENSE"', 'href="#license"')
content += '<h2 id="license">Licence</h2><pre>' + escape((root / "LICENSE").read_text()) + '</pre>'
page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>3D SpaceMouse Linux · Installation guide</title>
<style>
body{margin:2em auto;padding:0 5%;max-width:52em;color:#19334b;font:17px/1.55 system-ui}
nav{display:flex;gap:1em;flex-wrap:wrap;border-bottom:1px solid #bad1de;padding-bottom:1em}
h2{margin-top:2em;border-top:1px solid #bad1de;padding-top:.6em}
h3,a{color:#00675e}td,th{padding:.6em;text-align:left;border-bottom:1px solid #bad1de}
img{max-height:280px;max-width:100%;height:auto}pre,code{overflow-wrap:anywhere;white-space:pre-wrap}
code{background:#edf3f6}li{margin:.5em 0}table{width:100%;border-collapse:collapse}
</style><nav><a href="#install-and-test">Install</a><a href="#use-onshape">Onshape</a>
<a href="#troubleshooting">Troubleshooting</a><a href="#adjust-sensitivity">Sensitivity</a>
<a href="#license">Licence</a></nav>"""
Path(sys.argv[1]).write_text(page + content + "</html>")
