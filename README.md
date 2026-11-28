# deepmuse-site

Static deepmuse.com, migrated from Webflow (site `5bfdb0fbfcbce248a41bba88`). Served by GitHub Pages; video is served from `/videos/` in this repo.

## Build
The site is built from a wget mirror of the live site (no Webflow export needed):
1. `bash backup-webflow.sh` (asset + live-page backup to `deepmuse-backup/`).
2. Mirror the pages with `wget --page-requisites --span-hosts --adjust-extension -e robots=off` (no `--convert-links`).
3. `python3 -I scripts/build-from-mirror.py MIRROR --extra EXTRA --backup deepmuse-backup`
4. It must print `Remaining external Webflow refs: none`.

Known missing: `/videos/rsi-screen-1080p.mp4` (Webflow returns 403 for the original upload).

`scripts/import-webflow-export.sh` is the older path for a Webflow Code Export zip.

## Pages
Settings → Pages → Deploy from branch `main`, `/` root. Custom domain `www.deepmuse.com` (see `CNAME`).

## Routes
`/`, `/here/`, `/rsi/`, `/rsi/dashboard/`, `/untitled/v1/`, `/untitled/v2/`, `/privacy/`, `/privacy-plago/`, `/blog/`, `404.html`.
