"""Export this local study as one offline HTML file; no network or application changes."""
from pathlib import Path
import argparse
import base64
import re

parser = argparse.ArgumentParser()
parser.add_argument('output', type=Path)
args = parser.parse_args()
source = Path(__file__).resolve().parent
css = (source / 'review.css').read_text()
css = re.sub(r"url\('([^']+\.ttf)'\)", lambda m: 'url(data:font/ttf;base64,' + base64.b64encode((source / m.group(1)).resolve().read_bytes()).decode() + ')', css)
html = (source / 'index.html').read_text().replace('<link rel="stylesheet" href="review.css">', '<style>' + css + '</style>').replace('<script src="review.js"></script>', '<script>' + (source / 'review.js').read_text() + '</script>')
html = html.replace('<a href="../../../product/BRAND_TRANSITION.md">Approved transition spec ↗</a>', '<span>Exploration · synthetic data · approval pending</span>')
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(html)
