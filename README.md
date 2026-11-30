# digiex.github.io

The Digiex organisation's site on GitHub Pages: https://digiex.github.io/

It's built from the organisation's public repositories by `build.py`:

- **Projects:** the repositories with a GitHub Pages site, each a tile linking to its documentation
  (`https://digiex.github.io/<repository>/`) and its source, with the first picture on its site where it has one.
- **More repositories:** the rest, as links to them on GitHub.
- **`sitemap.xml`:** a sitemap index of each project site's own `sitemap.xml`, and `sitemap-root.xml` with this page and
  the project sites that have none.
- **`robots.txt`:** everything may be crawled, and where the sitemaps are.
- **`llms.txt`** ([llmstxt.org](https://llmstxt.org/)): the projects and their docs, for language models and agents.

The page itself is `template.html`, styled after [digiex.net](https://digiex.net/): Metro, flat colour and square tiles.
It follows the browser's light or dark setting, and a toggle in the menu picks one (remembered in the browser).

## Building

```
python build.py
```

writes the site to `dist`. It needs only Python 3.8 or later. Set `GITHUB_TOKEN` for more GitHub API requests than the
unauthenticated limit allows (`GITHUB_TOKEN=$(gh auth token) python build.py`).

`.github/workflows/pages.yml` builds and publishes it on every push, every day (so a new repository, or one that turns
on Pages, shows up on its own) and by hand from the Actions tab. The repository's Pages source is GitHub Actions.
