#!/usr/bin/env python3
"""Merge pull requests whose release time has come, then publish the site.

A pull request is released when it is open, not a draft, comes from a branch in
this repo, was opened by the repo's owner, has the "scheduled-release" label, and
has a line like this in its description (the UTC offset is required):

  Release: 2026-12-30T12:00+01:00

GitHub can start scheduled runs late. So a run picks up anything due in the next
WINDOW minutes and waits for the exact time.

See what is scheduled, without changing anything:
  GH_REPO=sachinfrayne/sachinfrayne.com python3 scripts/release_posts.py --dry-run

It needs the GitHub CLI (gh) and otherwise only the Python standard library.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

LABEL = "scheduled-release"
WINDOW = timedelta(minutes=50)
RELEASE_LINE = re.compile(r"^Release:[ \t]*(\S+)[ \t]*\r?$", re.M)
REPO = os.environ["GH_REPO"]
FIELDS = "number,title,body,author,isDraft,isCrossRepository,headRefOid,labels,state,mergeable,statusCheckRollup"


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, stdout=subprocess.PIPE, text=True).stdout


def release_time(body: str) -> datetime:
    """The release time in a description. Raises ValueError if it is not usable."""
    found = RELEASE_LINE.findall(body or "")
    if len(found) != 1:
        raise ValueError(f"expected one 'Release:' line, found {len(found)}")
    when = datetime.fromisoformat(found[0].replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError(f"the release time {found[0]} has no UTC offset, such as +01:00")
    return when


def allowed(pr: dict) -> bool:
    return (
        pr["state"] == "OPEN"
        and not pr["isDraft"]
        and not pr["isCrossRepository"]
        and pr["author"]["login"] == REPO.split("/")[0]
        and any(label["name"] == LABEL for label in pr["labels"])
    )


def view(number: int) -> dict:
    return json.loads(gh("pr", "view", str(number), "--repo", REPO, "--json", FIELDS))


def release(number: int, when: datetime) -> None:
    wait = (when - datetime.now(timezone.utc)).total_seconds()
    if wait > 0:
        print(f"#{number}: waiting {wait / 60:.1f} minutes until {when.isoformat()}")
        time.sleep(wait)

    # Read it again: it may have been changed, moved, or closed during the wait.
    pr = view(number)
    if not allowed(pr) or release_time(pr["body"]) != when:
        print(f"#{number}: changed while waiting, so it was not released")
        return
    bad = [
        c.get("name") or c.get("context")
        for c in pr["statusCheckRollup"]
        if (c.get("conclusion") or c.get("state")) not in ("SUCCESS", "NEUTRAL", "SKIPPED")
    ]
    if bad:
        raise RuntimeError(f"checks have not passed: {', '.join(bad)}")
    if pr["mergeable"] == "CONFLICTING":
        raise RuntimeError("it conflicts with main")
    gh("pr", "merge", str(number), "--repo", REPO, "--merge", "--match-head-commit", pr["headRefOid"])
    print(f"#{number}: merged at {datetime.now(timezone.utc).isoformat(timespec='seconds')}")


def publish() -> None:
    """Start a Pages build and wait until it is live."""
    main = json.loads(gh("api", f"repos/{REPO}/commits/main"))["sha"]
    gh("api", "-X", "POST", f"repos/{REPO}/pages/builds")
    for _ in range(60):
        time.sleep(10)
        build = json.loads(gh("api", f"repos/{REPO}/pages/builds/latest"))
        if build["commit"] == main and build["status"] == "built":
            print(f"Published {main[:7]}")
            return
        if build["status"] == "errored":
            raise RuntimeError(f"the Pages build failed: {build['error']}")
    raise RuntimeError("the Pages build did not finish within 10 minutes")


def main() -> int:
    dry_run = "--dry-run" in sys.argv[1:]
    prs = json.loads(gh("pr", "list", "--repo", REPO, "--label", LABEL, "--json", FIELDS))
    failed = False
    due: list[tuple[datetime, int]] = []
    for pr in prs:
        if not allowed(pr):
            print(f"#{pr['number']}: skipped (a draft, from a fork, or not opened by the owner)")
            continue
        try:
            when = release_time(pr["body"])
        except ValueError as err:
            print(f"::error::#{pr['number']}: {err}")
            failed = True
            continue
        print(f"#{pr['number']}: {pr['title']}, release at {when.isoformat()}")
        if when <= datetime.now(timezone.utc) + WINDOW:
            due.append((when, pr["number"]))

    if not due:
        print("Nothing to release now.")
    if dry_run:
        return failed

    for when, number in sorted(due):
        try:
            release(number, when)
            publish()
        except (RuntimeError, ValueError, subprocess.CalledProcessError) as err:
            print(f"::error::#{number} was not released: {err}")
            failed = True
    return failed


if __name__ == "__main__":
    sys.exit(main())
