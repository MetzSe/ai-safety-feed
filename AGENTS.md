# AI safety feed

One static page with the newest posts from a fixed list of AI safety blogs.

- `build.py`: fetches every feed in `FEEDS` (8 newest posts each), writes `dist/index.html` and `dist/feed.json`.
- Add or remove a blog: edit `FEEDS`. The filter buttons come from the `category` values.
- Build: `uv run --script build.py`. Preview: `uv run --no-project python -m http.server 8000 --directory dist`.
- A feed that fails prints `[WARN]` and is left out of that build. If all fail, the build stops and the old page stays online.
- `.github/workflows/deploy.yml`: builds and publishes to GitHub Pages every 2 hours and on each push to `main`.
- Substack blocks GitHub's servers (403) on `*.substack.com` addresses: use a blog's own domain where it has one. "Musings on the Alignment Problem" has none, so it is missing from the published page.
