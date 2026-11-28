#!/usr/bin/env python3
"""Build the static deepmuse.com site from a wget mirror of the live Webflow site.

Usage:
  python3 -I scripts/build-from-mirror.py MIRROR_DIR [--extra DIR] [--backup DIR]

MIRROR_DIR  wget mirror made WITHOUT --convert-links (host folders: www.deepmuse.com,
            deepmuse.webflow.io, cdn.prod.website-files.com, d3e54v103j8qbb.cloudfront.net, ...)
--extra     folder of extra files fetched by hand (files wget missed); names already flat
--backup    deepmuse-backup folder from backup-webflow.sh; its mp4/webm assets go to /videos/

Writes pages at clean paths in the repo root, plus /css, /js, /assets, /videos.
Prints a report of anything it could not localize.
"""
import argparse, re, shutil, sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SITE = "5bfdb0fbfcbce248a41bba88"
CDN_HOSTS = ["cdn.prod.website-files.com", "assets-global.website-files.com", "uploads-ssl.webflow.com"]
FORBIDDEN = re.compile(r"website-files\.com|webflow-prod-assets|uploads-ssl\.webflow|cloudfront\.net")
VIDEO_EXT = (".mp4", ".webm", ".mov")
ID_PREFIX = re.compile(r"^[0-9a-f]{24}_")

# mirror path -> output path
PAGES = {
    "www.deepmuse.com/index.html": "index.html",
    "www.deepmuse.com/rsi.html": "rsi/index.html",
    "www.deepmuse.com/rsi/dashboard.html": "rsi/dashboard/index.html",
    "www.deepmuse.com/untitled/v1.html": "untitled/v1/index.html",
    "www.deepmuse.com/untitled/v2.html": "untitled/v2/index.html",
    "www.deepmuse.com/privacy.html": "privacy/index.html",
    "www.deepmuse.com/privacy-plago.html": "privacy-plago/index.html",
    "www.deepmuse.com/blog.html": "blog/index.html",
    "www.deepmuse.com/404.html": "404.html",
    "deepmuse.webflow.io/here.html": "here/index.html",
}
# referenced by the live site but not downloadable (403): keep a local reference, report as missing
KNOWN_MISSING = {f"6abce9eb4368c5ab15f2a7a0_rsi-screen-1080p.mp4": "/videos/rsi-screen-1080p.mp4"}


def flat_name(name):
    return unquote(name.split("?", 1)[0]).replace(" ", "_")


def local_path(name):
    """Local root-absolute path for a CDN file name (basename, possibly %20/space-encoded)."""
    n = flat_name(name)
    low = n.lower()
    if low.endswith(VIDEO_EXT):
        return "/videos/" + ID_PREFIX.sub("", n)
    if low.endswith(".css"):
        return "/css/" + n
    if low.endswith(".js"):
        return "/js/" + n
    return "/assets/" + n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mirror")
    ap.add_argument("--extra")
    ap.add_argument("--backup")
    a = ap.parse_args()
    mirror = Path(a.mirror).resolve()

    # 1. collect files from CDN host folders (+ extra), copy to local folders, build URL map
    urlmap = {}  # full remote URL (any encoding variant) -> local path
    copied = {}

    def add(src: Path, remote_urls):
        dest = local_path(src.name)
        out = ROOT / dest.lstrip("/")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)
        copied[dest] = src
        for u in remote_urls:
            for v in {u, u.replace(" ", "%20"), unquote(u)}:
                urlmap[v] = dest

    for host in CDN_HOSTS + ["d3e54v103j8qbb.cloudfront.net"]:
        hdir = mirror / host
        if not hdir.is_dir():
            continue
        for f in hdir.rglob("*"):
            if f.is_file():
                rel = f.relative_to(hdir).as_posix()
                base = rel.split("?", 1)[0]
                urls = [f"https://{host}/{rel}", f"https://{host}/{base}"]
                urls += [f"https://{h}/{base}" for h in CDN_HOSTS]
                add(f, urls)

    if a.extra:
        for f in Path(a.extra).resolve().iterdir():
            if not f.is_file():
                continue
            n = f.name
            if n.startswith("webflow-badge-"):
                urls = [f"https://d3e54v103j8qbb.cloudfront.net/img/{n}"]
            else:
                m = ID_PREFIX.match(n)
                spaced = (m.group(0) + n[m.end():].replace("_", " ")) if m else n.replace("_", " ")
                urls = [f"https://{h}/{SITE}/{x}" for h in CDN_HOSTS for x in (n, spaced)]
                urls.append(f"https://s3.amazonaws.com/webflow-prod-assets/{SITE}/{n}")
            add(f, urls)

    if a.backup:
        for f in (Path(a.backup).resolve() / "assets").glob("*"):
            if f.suffix.lower() in VIDEO_EXT:
                add(f, [f"https://{h}/{SITE}/{f.name}" for h in CDN_HOSTS])

    # any other CDN file referenced by pages/CSS/JS/documents: take it from the backup if present
    if a.backup:
        bassets = Path(a.backup).resolve() / "assets"
        cdn_ref = re.compile(r'https://(?:%s)/%s/([^"\'\s)&,<>]+)' % ("|".join(map(re.escape, CDN_HOSTS)), SITE))
        texts = [mirror / p for p in PAGES] + [p for d in ("css", "js", "assets") for p in (ROOT / d).glob("*")
                                               if p.suffix in (".css", ".js", ".txt")]
        for p in texts:
            if not p.exists():
                continue
            for m in cdn_ref.finditer(p.read_text(encoding="utf-8", errors="replace")):
                url, name = m.group(0), m.group(1)
                if url in urlmap or name in KNOWN_MISSING:
                    continue
                src = bassets / flat_name(name)
                if src.exists():
                    add(src, [f"https://{h}/{SITE}/{name}" for h in CDN_HOSTS])

    for name, dest in KNOWN_MISSING.items():
        for h in CDN_HOSTS:
            urlmap[f"https://{h}/{SITE}/{name}"] = dest
        urlmap[f"https://s3.amazonaws.com/webflow-prod-assets/{SITE}/{name}"] = dest

    keys = sorted(urlmap, key=len, reverse=True)

    def localize(text):
        for k in keys:
            if k in text:
                text = text.replace(k, urlmap[k])
        return text

    # 2. CSS, JS and HTML documents stored as .txt (fetched by /here): rewrite CDN URLs
    for d in ("css", "js", "assets"):
        for f in (ROOT / d).glob("*"):
            if f.suffix not in (".css", ".js", ".txt"):
                continue
            t = f.read_text(encoding="utf-8")
            n = localize(t)
            if n != t:
                f.write_text(n, encoding="utf-8")

    # 3. pages
    def fix_internal(m):
        attr, path = m.group(1), m.group(2)
        path = path.strip("/")
        return f'{attr}="/{path + "/" if path else ""}"'

    for src_rel, out_rel in PAGES.items():
        src = mirror / src_rel
        if not src.exists():
            print(f"MISSING PAGE {src_rel}")
            continue
        t = src.read_text(encoding="utf-8")
        # SRI hashes no longer match localized/modified files; drop them (and crossorigin) on those tags
        t = re.sub(r'(<(?:script|link)\b[^>]*?)\s+integrity="[^"]*"', r"\1", t)
        t = re.sub(r'(<(?:script|link)\b[^>]*?(?:src|href)="(?:https://(?:%s)|https://d3e54v103j8qbb)[^>]*?)\s+crossorigin="anonymous"'
                   % "|".join(map(re.escape, CDN_HOSTS)), r"\1", t)
        t = re.sub(r'<link href="https://cdn\.prod\.website-files\.com" rel="preconnect"[^>]*>', "", t)
        t = localize(t)
        # internal links -> clean root-absolute URLs with trailing slash
        t = re.sub(r'(href)="https?://(?:www\.)?deepmuse\.(?:com|webflow\.io)(/[^"#?.]*)?"',
                   lambda m: fix_internal(re.match(r"(.*)\n(.*)", f"{m.group(1)}\n{m.group(2) or '/'}")), t)
        t = re.sub(r'(href)="(/[a-z0-9-]+(?:/[a-z0-9-]+)*)"', fix_internal, t)
        # footer script wrapped in <pre><code> by the Webflow embed
        t = re.sub(r'<pre class="code">\s*<code>\s*(<script>.*?</script>)\s*</code>\s*</pre>', r"\1", t, flags=re.S)
        t = re.sub(r'\sdata-wf-domain="[^"]*"', "", t)
        out = ROOT / out_rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(t, encoding="utf-8")

    # 4. report
    left = []
    for f in ROOT.rglob("*"):
        if f.is_file() and ".git" not in f.parts and "scripts" not in f.parts and f.suffix in (".html", ".css", ".js", ".txt"):
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for m in FORBIDDEN.finditer(line):
                    left.append(f"{f.relative_to(ROOT)}:{i}: {line[max(0, m.start() - 60):m.end() + 60]}")
    print(f"Copied {len(copied)} files; built {len(PAGES)} pages.")
    print("Known missing (referenced, not downloadable):", ", ".join(KNOWN_MISSING.values()))
    print("Remaining external Webflow refs:", "none" if not left else "")
    for l in left:
        print("  " + l)
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
