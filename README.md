# deepmuse-site

Static deepmuse.com, migrated from Webflow (site `5bfdb0fbfcbce248a41bba88`). Served by GitHub Pages; video served from Cloudflare R2 at `media.deepmuse.com`.

## Import
1. Webflow Designer → Export code → zip.
2. Run `backup-webflow.sh` (asset + live-page backup).
3. `scripts/import-webflow-export.sh webflow-export.zip deepmuse-backup`
4. Check that "Remaining external Webflow refs" prints `none`.
5. Upload `*.mp4` / `*.webm` from the backup to the R2 bucket `deepmuse-media`, named without the 24-char Webflow id prefix.

## Pages
Settings → Pages → Deploy from branch `main`, `/` root. Custom domain `www.deepmuse.com` (see `CNAME`).

## Routes
`/`, `/here/`, `/rsi/`, `/rsi/dashboard/`, `/untitled/v1/`, `/untitled/v2/`, `/privacy/`, `/privacy-plago/`, `/blog/`, `404.html`.
