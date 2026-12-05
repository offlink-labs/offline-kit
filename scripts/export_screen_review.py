"""Bundle built synthetic BR-02 screens as a single offline review HTML file."""
from pathlib import Path
import argparse, base64, re

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('build',type=Path)
parser.add_argument('output',type=Path)
a=parser.parse_args()
h=(a.build/'screen-review.html').read_text()
def style(m):
 p=a.build/m.group(1);s=p.read_text()
 s=re.sub(r'url\(([^)]+\.ttf)\)',lambda x:'url(data:font/ttf;base64,'+base64.b64encode((p.parent/x.group(1).strip('\"\'')).read_bytes()).decode()+')',s)
 return '<style>'+s+'</style>'
h=re.sub(r'<link rel="stylesheet"[^>]*href="([^"]+)"[^>]*>',style,h)
h=re.sub(r'<script type="module"[^>]*src="([^"]+)"[^>]*></script>',lambda m:'<script type="module">'+(a.build/m.group(1)).read_text().replace('</script','<\\/script')+'</script>',h)
a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(h)
print(a.output)
