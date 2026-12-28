# Nadi

- This repository is public. Keep server details, private links and keys out of it.
- `site/` is the website at https://nadi.newra.app, served by the Cloudflare Worker `nadi` (`wrangler.jsonc`). The rest is the Windows app.
- `site/stage.html`, `site/live.html`, `site/app/engine.zip` and `ear.js` and `collect.js` in `site/app/` and `extension/` are generated. After a change in `web/` or `engine/`, run `python build_site.py`; never edit them by hand.
- `web/ear.js` repeats `host/Spectrum.cs` and `host/Band.cs`: change them together. `node tests/ear.js` compares them on Windows after a build.
- Tests: `build\venv\Scripts\python tests\check.py` on Windows.
- Use a branch and a pull request, as in #1 and #2.
