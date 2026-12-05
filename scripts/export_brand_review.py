"""Bundle a built BR-01 gallery and local fonts into a standalone offline review."""
import argparse
import base64
from pathlib import Path
import re

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--entry', default='brand-review.html')
parser.add_argument('build', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
html = (args.build / args.entry).read_text()

def style(match):
    file = args.build / match.group(1)
    css = file.read_text()
    css = re.sub(r'url\(([^)]+\.ttf)\)', lambda m: 'url(data:font/ttf;base64,' + base64.b64encode((file.parent / m.group(1).strip('\"\'')).read_bytes()).decode() + ')', css)
    return '<style>' + css + '</style>'

html = re.sub(r'<link rel="stylesheet"[^>]*href="([^"]+)"[^>]*>', style, html)
html = re.sub(r'<script type="module"[^>]*src="([^"]+)"[^>]*></script>', lambda m: '<script type="module">' + (args.build / m.group(1)).read_text().replace('</script', '<\\/script') + '</script>', html)
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(html)
print(args.output)
