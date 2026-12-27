"""Build a standalone, offline browser-only HTML file from the exact editor source."""
from pathlib import Path
import base64, re, sys
root=Path(__file__).resolve().parents[1]; dist=root/'dist'
output=Path(sys.argv[1]) if len(sys.argv)>1 else root/'Klipin-Studio-Preview.html'
engine=(dist/'engine.js').read_text(); app=(dist/'app.js').read_text(); html=(dist/'index.html').read_text(); css=(dist/'styles.css').read_text()
exports=re.findall(r'^export (?:async )?function (\w+)\(',engine,re.M)
engine=re.sub(r'^export (?=(?:async )?function )','',engine,flags=re.M)
app=re.sub(r'^import\s*\{([\s\S]*?)\}\s*from\s*"\./engine\.js";',r'const {\1} = engine;',app,count=1)
for name,mime in [('demo.mp4','video/mp4'),('demo.srt','text/plain')]:
    uri=f'data:{mime};base64,'+base64.b64encode((dist/name).read_bytes()).decode()
    app=app.replace(f'fetch("./{name}")',f'fetch("{uri}")')
script='const engine = (() => {\n'+engine+'\nreturn {'+', '.join(exports)+'};\n})();\n(()=>{\n'+app+'\n})();'
# Prevent any literal closing script tags inside JavaScript strings from ending the element.
script=re.sub(r'</script',r'<\\/script',script,flags=re.I)
html=html.replace('<link rel="stylesheet" href="./styles.css" />','<style>\n'+css+'\n</style>')
html=html.replace('<script type="module" src="./app.js"></script>','<script type="module">\n'+script+'\n</script>')
assert './styles.css' not in html and './app.js' not in html and './engine.js' not in html
output.parent.mkdir(parents=True,exist_ok=True);output.write_text(html,encoding='utf-8');print(output,output.stat().st_size)
