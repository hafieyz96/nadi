# Nadi

- This repository is public. Keep server details, private links and keys out of it.
- `site/` is the website at https://nadi.newra.app, served by the Cloudflare Worker `nadi` (`wrangler.jsonc`). The rest is the Windows app.
- `site/stage.html` is generated. After a change to `web/app.html` or `engine/Styles.txt`, run `python build_site.py`; never edit it by hand.
- Tests: `build\venv\Scripts\python tests\check.py` on Windows.
- Use a branch and a pull request, as in #1 and #2.
