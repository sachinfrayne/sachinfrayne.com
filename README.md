# sachinfrayne.com

A static site served by GitHub Pages. The custom domain `sachinfrayne.com` is forwarded from GoDaddy to this repo, so pushing to `main` publishes the site. No server runs anywhere.

Site copy lives in `site.json` (name, intro, about paragraphs, topics, and links). HTML templates live in `templates/`, and styles live in `styles.css`. GitHub Pages shows `404.html` for any address that does not exist. Plans for posts are in the [GitHub issues](https://github.com/sachinfrayne/sachinfrayne.com/issues), under three pinned epics: [Qdrant engine posts](https://github.com/sachinfrayne/sachinfrayne.com/issues/37), [Qdrant deep dives](https://github.com/sachinfrayne/sachinfrayne.com/issues/38), and [other blogs](https://github.com/sachinfrayne/sachinfrayne.com/issues/39).

## Rules for blogs

- **Every post links back to the home page.** Keep the site header at the top of the page, copied from `templates/post.html`. It links to `../index.html`.
- **Every benchmark post includes a Pareto chart.** Plot recall against throughput, with the Pareto frontier (each variant's best trade-offs) as the bold line, and put it somewhere in the post with alt text. Build it from the benchmark's comparison CSV so the chart matches the data.
- **Images are optional, but any image needs alt text.** A hero image is recommended. If you add one, give the post's `blogs.json` entry `image` and `imageAlt`.
- **Review drafts locally before committing.** Open `index.html` in a browser and read the post there. Commit and push only after the owner has approved it.
- **`drafts/` is git-ignored.** Use it for private notes, research, and idea lists. Nothing in it is part of the site.

## Adding a blog

1. Copy `templates/post.html` to `blogs/your-slug.html` and write the post. Update the `<title>`, the `description`, and the `og:` tags (`og:title`, `og:description`, `og:url`, `og:image`) to match the post.
2. Optionally add a hero image at `images/your-slug.jpg` (full size, JPEG), show it at the top of the post, and write its alt text.
3. Add an entry to `blogs.json` with `title`, `date` (YYYY-MM-DD), `url` (`blogs/your-slug.html`), and `excerpt`. If the post has a hero image, also add `image` (`images/tiny/your-slug.jpg`) and `imageAlt`.
4. Set up the build once. macOS system Python does not allow `pip install` outside a virtual environment, so create one in the repo:

```bash
python3 -m venv .venv
.venv/bin/pip install Pillow
```

5. Regenerate the index and thumbnails:

```bash
.venv/bin/python scripts/build_index.py
```

The build creates `images/tiny/` thumbnails at 30% scale and writes `index.html`, with 10 posts per page, newest first. Extra pages are written as `page-N.html`. The build runs on your machine, and the output files are committed, so the site stays static.

6. Open `index.html` in your browser and check the post, its image, and the home link.
   Then check the links: `python scripts/check_links.py --offline` (add `--file blogs/your-slug.html` to check only the new post).
7. After approval, commit the post, its image and thumbnail, `blogs.json`, and the regenerated `index.html`, then push to `main`.

## Scheduling a post

A post can wait in a pull request and be released at a set time:

1. Put the post on its own branch, with the release date in the post and in `blogs.json`, and open a pull request.
2. Add a line with the release time to the description. The UTC offset is required (Madrid is `+01:00` in winter and `+02:00` in summer):

```
Release: 2026-12-30T12:00+01:00
```

3. Once the owner has approved the post, add the `scheduled-release` label and start its timer (this example is for pull request 12):

```bash
GH_REPO=sachinfrayne/sachinfrayne.com python3 scripts/release_posts.py --schedule 12
```

GitHub then holds a run of the `Release posts` workflow until 10 minutes before the release time. The run merges the pull request at that time and publishes the site. No computer has to be on. The longest wait is 30 days.

It only takes the owner's own pull requests, and only if their checks have passed. If the release time changes, edit the line and run the command again. To release by hand, merge the pull request. To cancel, remove the label.

See what is scheduled:

```bash
GH_REPO=sachinfrayne/sachinfrayne.com python3 scripts/release_posts.py --dry-run
```

This repo is public, so a waiting post can be read on GitHub before it is released.

## Tests

Unit tests for the scripts live in `tests/`. They use only the Python standard library, a fake GitHub, and a fake clock, so they need no network and change nothing:

```bash
python -m unittest
```

They cover what could go wrong without anyone noticing: a post released at the wrong time or without approval, an index that was not rebuilt after a change, and a broken link that is reported as fine. The workflow in `.github/workflows/tests.yml` runs them on every pull request and every push to `main`.

`scripts/check_links.py` checks every link in `index.html`, the posts, the reports, and the guides:

```bash
python scripts/check_links.py            # internal and external links
python scripts/check_links.py --offline  # internal links only, no network
```

Relative paths, `#anchors`, and links to `sachinfrayne.com` or to this repo's `main` branch on GitHub are checked against the local files, so a new post passes before it is deployed. External links are fetched. A site that blocks automated clients (401, 403, 429) is a warning, not a failure. The GitHub workflow in `.github/workflows/check-links.yml` runs it on every pull request, on every push to `main`, and every Monday. It uses only the Python standard library.

`scripts/check_blog_snippets.py` runs the Qdrant post's code blocks against a Qdrant server:

```bash
QDRANT_URL=http://localhost:6333 python scripts/check_blog_snippets.py
```

It needs a running Qdrant server (for example, `docker run -p 6333:6333 qdrant/qdrant`). It uses only the Python standard library.
