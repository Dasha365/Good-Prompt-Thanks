"""Reassemble the bundled viewer from the current index.html, CSS and JS."""
from pathlib import Path
import re
from base64 import b64encode
root=Path(__file__).resolve().parent
html=(root/'index.html').read_text(encoding='utf-8')
layout_placeholder='<script type="application/json" id="benchmarkLayouts" data-source="assets/map_layouts.json"></script>'
layout_json=(root/'assets/map_layouts.json').read_text(encoding='utf-8').replace('<','\\u003c')
html=html.replace(layout_placeholder,'<script type="application/json" id="benchmarkLayouts">'+layout_json+'</script>')
background=b64encode((root/'assets/image(1).webp').read_bytes()).decode('ascii')
html=html.replace('href="assets/image(1).webp"', 'href="data:image/webp;base64,'+background+'"')
html=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:'<style>\n'+(root/m[1]).read_text(encoding='utf-8')+'\n</style>',html)
html=re.sub(r'<script src="([^"]+)"></script>',lambda m:'<script>\n'+(root/m[1]).read_text(encoding='utf-8')+'\n</script>',html)
(root.parent/'vizualizator.html').write_text(html,encoding='utf-8')
print('Built visualization/vizualizator.html')
