"""The index builder, in a temporary folder, and the committed index against blogs.json."""

import contextlib
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import build_index as bi

ROOT = Path(__file__).resolve().parent.parent


def post(n, **changes):
    return {"title": f"Post {n}", "date": f"2026-01-{n:02}", "url": f"blogs/{n}.html", "excerpt": f"About {n}", **changes}


class BuildCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(ROOT / "templates", self.root / "templates")
        shutil.copy(ROOT / "site.json", self.root)
        for name, value in (
            ("ROOT", self.root),
            ("BLOGS_JSON", self.root / "blogs.json"),
            ("SITE_JSON", self.root / "site.json"),
            ("TEMPLATES_DIR", self.root / "templates"),
            ("shrink_images", lambda: None),  # needs Pillow, and is not what we test
        ):
            patcher = mock.patch.object(bi, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def build(self, blogs):
        (self.root / "blogs.json").write_text(json.dumps(blogs), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            bi.main()
        return (self.root / "index.html").read_text(encoding="utf-8")


class Build(BuildCase):
    def test_lists_posts_newest_first(self):
        page = self.build([post(2), post(9), post(5)])
        self.assertEqual(re.findall(r">Post (\d)<", page), ["9", "5", "2"])
        self.assertIn('<time datetime="2026-01-09">9 January 2026</time>', page)

    def test_fills_every_placeholder(self):
        self.assertNotIn("{{", self.build([post(1)]))

    def test_splits_pages_and_removes_old_ones(self):
        self.build([post(n) for n in range(1, 22)])
        second = (self.root / "page-2.html").read_text(encoding="utf-8")
        self.assertEqual(second.count('class="post-card-title"'), 10)
        self.assertIn('<a href="index.html">1</a>', second)
        self.assertTrue((self.root / "page-3.html").exists())
        page = self.build([post(1)])
        self.assertEqual(list(self.root.glob("page-*.html")), [])
        self.assertNotIn('class="pagination"', page)

    def test_escapes_text(self):
        page = self.build([post(1, title="<b>Tom & Jerry</b>", image="images/tiny/1.jpg", imageAlt='A "quote"')])
        self.assertIn("&lt;b&gt;Tom &amp; Jerry&lt;/b&gt;", page)
        self.assertIn('alt="A &quot;quote&quot;"', page)

    def test_refuses_an_entry_with_a_missing_field(self):
        for key in ("title", "date", "url", "excerpt"):
            entry = post(1)
            del entry[key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                self.build([entry])


class CommittedSite(BuildCase):
    """Catches a post that was added or changed without running the build."""

    def setUp(self):
        self.blogs = json.loads((ROOT / "blogs.json").read_text(encoding="utf-8"))
        super().setUp()

    def test_index_is_up_to_date(self):
        self.build(self.blogs)
        pages = lambda root: {p.name: p.read_text(encoding="utf-8") for p in [root / "index.html", *root.glob("page-*.html")]}
        self.assertEqual(pages(ROOT), pages(self.root), "run scripts/build_index.py and commit the result")

    def test_each_post_has_the_same_date_as_its_entry(self):
        for blog in self.blogs:
            with self.subTest(url=blog["url"]):
                page = (ROOT / blog["url"]).read_text(encoding="utf-8")
                self.assertIn(f'<time datetime="{blog["date"]}">{bi.format_date(blog["date"])}</time>', page)


if __name__ == "__main__":
    unittest.main()
