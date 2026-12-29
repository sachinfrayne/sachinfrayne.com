"""The release script, with a fake GitHub and a fake clock. Nothing here touches the network."""

import contextlib
import io
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

os.environ["GH_REPO"] = "owner/site"
from scripts import release_posts as rp  # noqa: E402

NOON = datetime(2027, 1, 7, 11, 0, tzinfo=timezone.utc)  # 12:00 in Madrid


def pull(number=1, **changes):
    pr = {
        "number": number,
        "title": f"Post {number}",
        "body": "Adds a post.\n\nRelease: 2027-01-07T12:00+01:00\n",
        "author": {"login": "owner"},
        "isDraft": False,
        "isCrossRepository": False,
        "headRefOid": f"sha{number}",
        "labels": [{"name": rp.LABEL}],
        "state": "OPEN",
        "mergeable": "MERGEABLE",
        "statusCheckRollup": [{"name": "check-links", "conclusion": "SUCCESS"}],
    }
    return {**pr, **changes}


class ReleaseCase(unittest.TestCase):
    def setUp(self):
        self.now = NOON - timedelta(minutes=10)
        self.prs = {}
        self.calls = []
        self.merges = []  # (number, time)
        self.on_sleep = lambda: None
        self.build = {"commit": "main-sha", "status": "built"}
        case = self

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return case.now.astimezone(tz)

        def sleep(seconds):
            case.now += timedelta(seconds=seconds)
            case.on_sleep()

        for target, new in (("datetime", Clock), ("gh", self.gh)):
            patcher = mock.patch.object(rp, target, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(rp.time, "sleep", sleep)
        patcher.start()
        self.addCleanup(patcher.stop)

    def gh(self, *args):
        self.calls.append(args)
        if args[:2] == ("pr", "list"):
            return json.dumps(list(self.prs.values()))
        if args[:2] == ("pr", "view"):
            return json.dumps(self.prs[int(args[2])])
        if args[:2] == ("pr", "merge"):
            number = int(args[2])
            self.assertEqual(args[args.index("--match-head-commit") + 1], self.prs[number]["headRefOid"])
            self.merges.append((number, self.now))
            self.prs[number]["state"] = "MERGED"
            return ""
        if args[-1].endswith("/commits/main"):
            return json.dumps({"sha": "main-sha"})
        if args[-1].endswith("/pages/builds/latest"):
            return json.dumps(self.build)
        return ""

    def run_main(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["release_posts.py", *argv]), contextlib.redirect_stdout(out):
            code = rp.main()
        self.out = out.getvalue()
        return int(code)

    def asked_for_build(self):
        return any(c[-1].endswith("/pages/builds") and "POST" in c for c in self.calls)


class ReleaseTime(unittest.TestCase):
    def test_reads_the_time_with_its_offset(self):
        self.assertEqual(rp.release_time("Hi\r\nRelease: 2027-01-07T12:00+01:00\r\nBye"), NOON)
        self.assertEqual(rp.release_time("Release: 2027-01-07T11:00Z"), NOON)

    def test_refuses_anything_unclear(self):
        for body in (
            None,
            "No line here",
            "Release: 2027-01-07T12:00",  # no offset, so noon where?
            "Release: tomorrow",
            "Release: 2027-01-07T12:00+01:00\nRelease: 2027-01-08T12:00+01:00",
            "We Release: 2027-01-07T12:00+01:00",
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                rp.release_time(body)


class Release(ReleaseCase):
    def test_waits_and_merges_at_the_release_time_then_publishes(self):
        self.prs = {1: pull()}
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.merges, [(1, NOON)])
        self.assertTrue(self.asked_for_build())

    def test_leaves_a_later_post_alone(self):
        self.now = NOON - timedelta(days=1)
        self.prs = {1: pull()}
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.merges, [])
        self.assertFalse(self.asked_for_build())

    def test_releases_an_overdue_post_at_once(self):
        self.now = NOON + timedelta(hours=3)
        self.prs = {1: pull()}
        self.run_main()
        self.assertEqual(self.merges, [(1, self.merges[0][1])])
        self.assertEqual(self.merges[0][1], NOON + timedelta(hours=3))

    def test_releases_the_earliest_post_first(self):
        self.prs = {
            1: pull(1, body="Release: 2027-01-07T12:05+01:00"),
            2: pull(2, body="Release: 2027-01-07T12:00+01:00"),
        }
        self.run_main()
        self.assertEqual([n for n, _ in self.merges], [2, 1])

    def test_dry_run_changes_nothing(self):
        self.now = NOON
        self.prs = {1: pull()}
        self.run_main("--dry-run")
        self.assertEqual([c[:2] for c in self.calls], [("pr", "list")])

    def test_never_releases_what_the_owner_did_not_approve(self):
        for change in (
            {"isDraft": True},
            {"isCrossRepository": True},
            {"author": {"login": "someone-else"}},
            {"labels": []},
            {"state": "CLOSED"},
        ):
            with self.subTest(change=change):
                self.prs = {1: pull(**change)}
                self.run_main()
                self.assertEqual(self.merges, [])

    def test_stops_if_the_pull_request_changes_during_the_wait(self):
        for change in (
            {"labels": []},
            {"state": "CLOSED"},
            {"body": "Release: 2027-02-01T12:00+01:00"},
        ):
            with self.subTest(change=change):
                self.now = NOON - timedelta(minutes=10)
                self.prs = {1: pull()}
                self.on_sleep = lambda: self.prs[1].update(change)
                self.run_main()
                self.assertEqual(self.merges, [])

    def test_does_not_merge_with_failed_or_running_checks_or_conflicts(self):
        for change in (
            {"statusCheckRollup": [{"name": "check-links", "conclusion": "FAILURE"}]},
            {"statusCheckRollup": [{"name": "check-links", "conclusion": "", "status": "IN_PROGRESS"}]},
            {"statusCheckRollup": [{"context": "ci", "state": "PENDING"}]},
            {"mergeable": "CONFLICTING"},
        ):
            with self.subTest(change=change):
                self.prs = {1: pull(**change)}
                self.assertEqual(self.run_main(), 1)
                self.assertEqual(self.merges, [])

    def test_one_bad_post_does_not_hold_back_the_next(self):
        self.prs = {1: pull(1, body="Release: soon"), 2: pull(2, mergeable="CONFLICTING"), 3: pull(3)}
        self.assertEqual(self.run_main(), 1)
        self.assertEqual([n for n, _ in self.merges], [3])


class Publish(ReleaseCase):
    def test_reports_a_build_that_never_finishes(self):
        for build in ({"commit": "main-sha", "status": "errored"}, {"commit": "old-sha", "status": "built"}):
            with self.subTest(build=build):
                self.build = build
                self.prs = {1: pull()}
                self.assertEqual(self.run_main(), 1)

    def test_accepts_a_good_build_after_a_failed_duplicate(self):
        self.build = {"commit": "main-sha", "status": "errored"}
        self.on_sleep = lambda: self.now > NOON + timedelta(seconds=30) and self.build.update(status="built")
        self.prs = {1: pull()}
        self.assertEqual(self.run_main(), 0)


class Schedule(ReleaseCase):
    def wait_timer(self):
        found = [a for c in self.calls for a in c if a.startswith("wait_timer=")]
        return int(found[0].split("=")[1]) if found else None

    def test_holds_the_run_until_ten_minutes_before(self):
        self.now = NOON - timedelta(days=2)
        self.prs = {12: pull(12)}
        self.assertEqual(self.run_main("--schedule", "12"), 0)
        self.assertEqual(self.wait_timer(), 2 * 24 * 60 - 10)
        self.assertIn(("workflow", "run", rp.WORKFLOW, "--repo", "owner/site", "-f", "environment=release-12"), self.calls)

    def test_does_not_wait_when_the_time_is_close_or_past(self):
        self.now = NOON - timedelta(minutes=3)
        self.prs = {12: pull(12)}
        self.run_main("--schedule", "12")
        self.assertEqual(self.wait_timer(), 0)

    def test_refuses_more_than_30_days_and_unapproved_posts(self):
        for days, change in ((31, {}), (2, {"labels": []}), (2, {"isDraft": True})):
            with self.subTest(days=days, change=change):
                self.now = NOON - timedelta(days=days)
                self.calls = []
                self.prs = {12: pull(12, **change)}
                self.assertEqual(self.run_main("--schedule", "12"), 1)
                self.assertEqual([c[:2] for c in self.calls], [("pr", "view")])


if __name__ == "__main__":
    unittest.main()
