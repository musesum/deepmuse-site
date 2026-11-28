#!/usr/bin/env bash
# Usage: scripts/import-webflow-export.sh path/to/webflow-export.zip path/to/deepmuse-backup
# Unpacks the Webflow Code Export into the repo root, converts X.html -> X/index.html,
# localizes Webflow CDN URLs, and points videos at media.deepmuse.com.
set -euo pipefail
zip="$1"; backup="${2:-}"; root="$(cd "$(dirname "$0")/.." && pwd)"; cd "$root"
tmp=$(mktemp -d); unzip -q "$zip" -d "$tmp"
src="$tmp"; [ "$(ls "$tmp" | wc -l)" -eq 1 ] && [ -d "$tmp/$(ls "$tmp")" ] && src="$tmp/$(ls "$tmp")"
cp -R "$src"/. "$root"/
rm -f 401.html
# clean URLs
for f in $(find . -name '*.html' -not -path './.git/*' -not -name index.html -not -name 404.html); do
  d="${f%.html}"; mkdir -p "$d"; git mv -f "$f" "$d/index.html" 2>/dev/null || mv "$f" "$d/index.html"
done
python3 - <<'PY'
import re,pathlib
root=pathlib.Path(".")
pages=[p for p in root.rglob("*.html") if ".git" not in p.parts]
cdn=re.compile(r'https://(?:cdn\.prod\.website-files\.com|assets-global\.website-files\.com|uploads-ssl\.webflow\.com|s3\.amazonaws\.com/webflow-prod-assets)/[0-9a-f]{24}/([^"\'\s)]+)')
for p in pages:
    t=p.read_text()
    # relative -> root-absolute for exported folders
    t=re.sub(r'(href|src)="(?:\.\./)*(css|js|images|fonts|documents|videos)/', r'\1="/\2/', t)
    t=re.sub(r'href="(?:\.\./)*([a-z0-9-]+(?:/[a-z0-9-]+)?)\.html"', lambda m: 'href="/'+('' if m.group(1)=='index' else m.group(1)+'/')+'"', t)
    t=re.sub(r'href="(?:\.\./)*index\.html"', 'href="/"', t)
    # videos -> R2, everything else -> /images
    def repl(m):
        name=m.group(1)
        if re.search(r'\.(mp4|webm|mov)$', name, re.I): return "https://media.deepmuse.com/"+name.split("_",1)[-1]
        if name.endswith(".txt"): return "/documents/"+name
        return "/images/"+name
    t=cdn.sub(repl,t)
    t=t.replace('<pre class="code">\n<code>\n','').replace('</code>\n</pre>','')
    t=re.sub(r'\sdata-wf-domain="[^"]*"','',t)
    p.write_text(t)
PY
[ -n "$backup" ] && [ -d "$backup/assets" ] && for f in "$backup"/assets/*; do
  n=$(basename "$f"); case "$n" in *.mp4|*.webm) ;; *.txt) mkdir -p documents; cp -n "$f" "documents/$n";; *) cp -n "$f" "images/$n";; esac
done
echo "Remaining external Webflow refs:"; grep -rnoE 'website-files\.com|webflow-prod-assets|uploads-ssl\.webflow' --include='*.html' --include='*.css' . || echo "none"
