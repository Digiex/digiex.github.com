#!/usr/bin/env python3
"""Builds digiex.github.io from the Digiex organisation's public repositories.

    python build.py [--out dist]

Lists the organisation's public repositories on GitHub. Those with a GitHub
Pages site are shown as project blocks linking to their sites; the rest as a
list of links to their repositories. Also writes the files that point search
engines and agents at the project sites, which live under this one
(digiex.github.io/<repository>/):

- sitemap.xml: a sitemap index of each project site's own sitemap.xml, and
  sitemap-root.xml with this page and the project sites that have none
- robots.txt: everything allowed, and where the sitemaps are
- llms.txt: what Digiex's projects are and where their docs are, for agents

GITHUB_TOKEN, when set (as in GitHub Actions), is used for the API, which
allows far more requests than without one. Needs only Python 3.8 or later.
"""

import argparse
import datetime
import html
import json
import os
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request

ORG = "Digiex"
SITE = "https://digiex.github.io/"
SITE_REPO = "digiex.github.io"
HOME = "https://digiex.net/"
ROOT = os.path.dirname(os.path.abspath(__file__))

# GitHub's own colours for the languages Digiex's repositories are in.
LANGUAGE_COLOURS = {
    "C#": "#178600", "C": "#555555", "C++": "#f34b7d", "Java": "#b07219", "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6", "Python": "#3572A5", "PowerShell": "#012456", "Shell": "#89e051",
    "HTML": "#e34c26", "CSS": "#563d7c", "PHP": "#4F5D95", "Dockerfile": "#384d54", "Go": "#00ADD8",
    "Rust": "#dea584", "Lua": "#000080",
}


# Metro's tile colours, for the projects without a picture: Digiex's blue first
# (the theme's: lighter in the light theme, as on digiex.net).
METRO = ["var(--blue)", "#00a300", "#9f00a7", "#da532c", "#00aba9", "#b91d47", "#e3a21a", "#603cba"]


def api(path):
    """Every page of a GitHub API list."""
    items = []
    url = "https://api.github.com/" + path
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "digiex.github.io-build"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    while url:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            items.extend(json.load(response))
            url = None
            for part in (response.headers.get("Link") or "").split(","):
                if 'rel="next"' in part:
                    url = part[part.index("<") + 1:part.index(">")]
    return items


def exists(url):
    """Whether a URL answers 200 (a project site's sitemap, say)."""
    try:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "digiex.github.io-build"})
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


def first_picture(site):
    """The first picture on a project site's home page (a screenshot, say), or None."""
    import re
    try:
        request = urllib.request.Request(site, headers={"User-Agent": "digiex.github.io-build"})
        with urllib.request.urlopen(request, timeout=20) as response:
            text = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError):
        return None
    main = text[text.find('role="main"'):] if 'role="main"' in text else text
    for src in re.findall(r'<img[^>]+src="([^"]+)"', main):
        if src.endswith(".svg") or "shields.io" in src or "badge" in src:
            continue
        return urllib.parse.urljoin(site, src)
    return None


def repositories():
    repos = [r for r in api("orgs/%s/repos?type=public&per_page=100" % ORG)
             if not r["private"] and r["name"].lower() not in (SITE_REPO, "digiex.github.com")]
    projects, others = [], []
    for r in repos:
        repo = {
            "name": r["name"],
            "description": (r.get("description") or "").strip(),
            "url": r["html_url"],
            "language": r.get("language") or "",
            "stars": r.get("stargazers_count") or 0,
            "pushed": (r.get("pushed_at") or "")[:10],
            "archived": r.get("archived", False),
            "fork": r.get("fork", False),
            "topics": r.get("topics") or [],
        }
        if r.get("has_pages") and not r.get("fork"):
            repo["site"] = SITE + r["name"] + "/"
            repo["sitemap"] = repo["site"] + "sitemap.xml" if exists(repo["site"] + "sitemap.xml") else None
            repo["picture"] = first_picture(repo["site"])
            projects.append(repo)
        else:
            others.append(repo)
    # The latest work first.
    projects.sort(key=lambda r: r["pushed"], reverse=True)
    others.sort(key=lambda r: r["pushed"], reverse=True)
    return projects, others


def e(text):
    return html.escape(text, quote=True)


def month(date):
    if not date:
        return ""
    d = datetime.date.fromisoformat(date)
    return d.strftime("%b %Y")


def language(repo):
    if not repo["language"]:
        return ""
    colour = LANGUAGE_COLOURS.get(repo["language"], "#8b949e")
    return '<span class="lang"><span class="dot" style="background:%s"></span>%s</span>' % (colour, e(repo["language"]))


def project_block(repo, index):
    stars = '<span class="stars" title="Stars on GitHub">&#9733; %d</span>' % repo["stars"] if repo["stars"] else ""
    return """
      <article class="project" style="--tile:{tile}">
        <a class="project-link" href="{site}" aria-label="{name}: documentation"></a>
        <div class="project-art{pictured}" aria-hidden="true">{art}</div>
        <div class="project-body">
          <h3>{name}</h3>
          <p>{description}</p>
          <div class="meta">{language}{stars}<span>Updated {updated}</span></div>
          <div class="actions">
            <a class="button primary" href="{site}">Documentation <span aria-hidden="true">&rarr;</span></a>
            <a class="button" href="{url}">Source</a>
          </div>
        </div>
      </article>""".format(
        tile=METRO[index % len(METRO)], site=e(repo["site"]),
        pictured=" pictured" if repo.get("picture") else "",
        art=('<img src="%s" alt="" loading="lazy">' % e(repo["picture"])) if repo.get("picture")
        else "<span>%s</span>" % e(repo["name"]), name=e(repo["name"]),
        description=e(repo["description"] or "A Digiex project."), language=language(repo), stars=stars,
        updated=e(month(repo["pushed"])), url=e(repo["url"]))


def other_item(repo):
    tags = []
    if repo["fork"]:
        tags.append('<span class="tag">fork</span>')
    if repo["archived"]:
        tags.append('<span class="tag">archived</span>')
    return """
        <li>
          <a href="{url}"><span class="name">{name}</span>{tags}</a>
          <span class="desc">{description}</span>
          <span class="meta">{language}<span>{year}</span></span>
        </li>""".format(url=e(repo["url"]), name=e(repo["name"]), tags="".join(tags),
                        description=e(repo["description"]), language=language(repo), year=e(repo["pushed"][:4]))


def page(projects, others, built):
    with open(os.path.join(ROOT, "template.html"), encoding="utf-8") as f:
        template = f.read()
    structured = {
        "@context": "https://schema.org", "@type": "Organization", "name": "Digiex", "url": HOME,
        "logo": SITE + "assets/digiex-logo.png", "sameAs": ["https://github.com/" + ORG, SITE],
    }
    return (template
            .replace("{{projects}}", "".join(project_block(r, i) for i, r in enumerate(projects)))
            .replace("{{others}}", "".join(other_item(r) for r in others))
            .replace("{{project_count}}", str(len(projects)))
            .replace("{{other_count}}", str(len(others)))
            .replace("{{built}}", e("%d %s" % (built.day, built.strftime("%B %Y"))))
            .replace("{{structured}}", json.dumps(structured)))


def sitemaps(projects, built):
    """The index of every sitemap, and the root's own for the pages without one."""
    day = built.isoformat()
    index = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
             "  <sitemap><loc>%ssitemap-root.xml</loc><lastmod>%s</lastmod></sitemap>" % (SITE, day)]
    root = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            "  <url><loc>%s</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>"
            % (SITE, day)]
    for r in projects:
        if r["sitemap"]:
            index.append("  <sitemap><loc>%s</loc></sitemap>" % e(r["sitemap"]))
        else:
            root.append("  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (e(r["site"]), r["pushed"]))
    index.append("</sitemapindex>")
    root.append("</urlset>")
    return "\n".join(index) + "\n", "\n".join(root) + "\n"


def robots(projects):
    lines = ["# digiex.github.io: Digiex's open source projects. Everything may be crawled.",
             "User-agent: *", "Allow: /", "",
             "Sitemap: %ssitemap.xml" % SITE]
    lines += ["Sitemap: %s" % r["sitemap"] for r in projects if r["sitemap"]]
    return "\n".join(lines) + "\n"


def llms(projects, others):
    """llms.txt (llmstxt.org): what's here, for language models and agents."""
    lines = ["# Digiex", "",
             "> Digiex (%s) is a technology and gaming community, founded in 2004. These are its open source "
             "projects, from the %s organisation on GitHub (https://github.com/%s)." % (HOME, ORG, ORG), "",
             "Each project below has a documentation site under %s<repository>/, with its own sitemap.xml "
             "where it has one. The source of each is on GitHub." % SITE, "",
             "## Project sites", ""]
    for r in projects:
        extra = " Sitemap: %s" % r["sitemap"] if r["sitemap"] else ""
        lines.append("- [%s](%s): %s. Source: %s.%s" % (r["name"], r["site"],
                                                       (r["description"] or "A Digiex project").rstrip("."),
                                                       r["url"], extra))
    lines += ["", "## Other repositories", ""]
    for r in others:
        notes = ", ".join(n for n in ("fork" if r["fork"] else "", "archived" if r["archived"] else "") if n)
        lines.append("- [%s](%s): %s%s" % (r["name"], r["url"], r["description"] or "No description.",
                                           " (%s)" % notes if notes else ""))
    lines += ["", "## Optional", "", "- [Digiex forums and downloads](%s): the community, its threads and "
              "downloads, such as the projects' release packages" % HOME, ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default=os.path.join(ROOT, "dist"), help="Where to write the site (dist).")
    args = parser.parse_args()
    projects, others = repositories()
    built = datetime.date.today()
    if os.path.isdir(args.out):
        shutil.rmtree(args.out)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(args.out, "assets"))
    files = {
        "index.html": page(projects, others, built),
        "robots.txt": robots(projects),
        "llms.txt": llms(projects, others),
        ".nojekyll": "",
    }
    files["sitemap.xml"], files["sitemap-root.xml"] = sitemaps(projects, built)
    for name, text in files.items():
        with open(os.path.join(args.out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    shutil.copy(os.path.join(ROOT, "assets", "favicon.png"), os.path.join(args.out, "favicon.png"))
    print("%d project sites, %d other repositories: %s" % (len(projects), len(others), args.out))
    for r in projects:
        print("  %s %s%s" % (r["name"], r["site"], "" if r["sitemap"] else " (no sitemap)"))


if __name__ == "__main__":
    sys.exit(main())
