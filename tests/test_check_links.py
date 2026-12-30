"""The link checker, on a small made-up site. External sites are faked."""

import contextlib
import io
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from scripts import check_links as cl


class LinkCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for name, value in (("ROOT", self.root), ("_cache", {})):
            patcher = mock.patch.object(cl, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.write("index.html", '<h2 id="writing">Writing</h2>')
        self.write("guides/setup.md", "# Set up: step 1\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_main(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["check_links.py", *argv]), contextlib.redirect_stdout(out):
            code = cl.main()
        self.out = out.getvalue()
        return code


class Internal(LinkCase):
    def check(self, url):
        return cl.check_internal(self.root / "blogs" / "a.html", url)

    def test_good_links(self):
        self.write("blogs/a.html", '<p id="here"></p>')
        for url in (
            "../index.html",
            "../index.html#writing",
            "#here",
            "/index.html",
            "https://sachinfrayne.com/",
            "https://sachinfrayne.com/index.html#writing",
            "https://github.com/sachinfrayne/sachinfrayne.com/blob/main/guides/setup.md#set-up-step-1",
        ):
            with self.subTest(url=url):
                self.assertIsNone(self.check(url))

    def test_broken_links(self):
        self.write("blogs/a.html", "")
        for url, error in (
            ("../nope.html", "missing file"),
            ("../index.html#nope", "no #nope"),
            ("https://sachinfrayne.com/blogs/nope.html", "missing file"),
            ("../../secret.txt", "outside the repo"),
        ):
            with self.subTest(url=url):
                self.assertIn(error, self.check(url) or "no error")


class External(unittest.TestCase):
    def fetch(self, *answers):
        """Fetch a URL from a site that gives these answers: a status code or an error."""
        def urlopen(req, timeout):
            answer = answers[min(len(asked), len(answers) - 1)]
            asked.append(req.get_method())
            if isinstance(answer, Exception):
                raise answer
            if answer >= 400:
                raise urllib.error.HTTPError(req.full_url, answer, "", {}, None)
            return contextlib.nullcontext(mock.Mock(status=answer))

        asked = []
        with mock.patch.object(cl.urllib.request, "urlopen", urlopen), mock.patch.object(cl.time, "sleep"):
            return cl.fetch("https://example.com/")[0]

    def test_statuses(self):
        for answers, status in (
            ([200], "ok"),
            ([405, 200], "ok"),  # refuses HEAD, allows GET
            ([503, 503, 200], "ok"),  # down for a moment
            ([404], "broken"),
            ([500], "broken"),
            ([403], "warn"),  # blocks automated clients
            ([429], "warn"),
            ([urllib.error.URLError("no route")], "broken"),
        ):
            with self.subTest(answers=answers):
                self.assertEqual(self.fetch(*answers), status)


class Main(LinkCase):
    def test_fails_only_for_broken_links(self):
        self.write("blogs/a.html", '<a href="../index.html">ok</a><a href="mailto:a@b.c">m</a><a href="http://localhost:6333">l</a>')
        self.assertEqual(self.run_main("--offline"), 0)
        self.write("blogs/b.html", '<img src="../images/nope.jpg" />')
        cl._cache.clear()
        self.assertEqual(self.run_main("--offline"), 1)
        self.assertIn("blogs/b.html: ../images/nope.jpg", self.out)

    def test_external_results_decide_the_exit_code(self):
        self.write("blogs/a.html", '<a href="https://example.com/x#part">x</a>')
        for status, code in (("ok", 0), ("warn", 0), ("broken", 1)):
            with self.subTest(status=status), mock.patch.object(cl, "fetch", return_value=(status, "")) as fetch:
                self.assertEqual(self.run_main(), code)
                fetch.assert_called_once_with("https://example.com/x")

    def test_ignores_links_inside_markdown_code(self):
        self.write("guides/a.md", "```\n[x](nope.md)\n```\n`[y](nope.md)`\n")
        self.assertEqual(self.run_main("--offline"), 0)


if __name__ == "__main__":
    unittest.main()
