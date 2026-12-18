"""Optional local history. No network, identifiers in reports or raw campaign fields on disk."""
from contextlib import closing, contextmanager
from datetime import timedelta
import hmac
import os
import re
from pathlib import Path
import sqlite3
import stat

from check import reference, require


FILE = "campaign-checks.sqlite3"
FORM = "https://github.com/milesmatthias/check-campaign-links/issues/new?template=campaign-check.yml"
FIRST = "Checked a real campaign"
RETURN = "Checked another campaign on a later UTC day within 30 days"


def is_example(mode, rows):
    """Recognize the published fictional approvals even if an ID or date was changed."""
    if mode == "receipts":
        urls = {row["url"] for row in reference("receipts.json")["expected"]}
        return all(row["url"] in urls for row in rows)
    text = {row["text"] for row in reference("queue.json")["approved"]}
    text.update({
        "Winter menu, now online https://example.org/menu?utm_campaign=winter",
        "Our hours for the holidays.",
        "Find the full menu in the reply.",
        "https://example.org/menu?utm_source=x",
        "Read more https://example.org/menu?utm_campaign=winter",
        "The roastery is open.\n\nSee you this afternoon.",
        "Gift cards https://example.org/gifts?utm_campaign=winter",
    })
    edition = re.compile(r"New edition S\d\d\.\n\nHere is the release schedule\."
                         r"|Read edition S\d\d https://example\.org/news/s\d\d"
                         r"\?utm_source=x&utm_campaign=winter")
    return all(row["text"] in text or edition.fullmatch(row["text"]) for row in rows)


def private(path, folder):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) if folder else stat.S_ISREG(info.st_mode))
    if os.name == "posix":
        require(info.st_uid == os.getuid() and info.st_mode & 0o077 == 0)
        require(folder or info.st_nlink == 1)


@contextmanager
def ledger(directory, write):
    folder = Path(directory)
    if write:
        folder.mkdir(mode=0o700, exist_ok=True)
    private(folder, True)
    path = folder / FILE
    if write:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    private(path, False)
    uri = path.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db, db:
        db.execute("PRAGMA trusted_schema=off")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if write and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
            db.execute("CREATE TABLE local_key (salt BLOB NOT NULL)")
            db.execute("INSERT INTO local_key VALUES (?)", (os.urandom(32),))
            db.execute("CREATE TABLE batches (batch BLOB PRIMARY KEY, first_day TEXT,"
                       " flagged INTEGER NOT NULL)")
            db.execute("CREATE TABLE jobs (job BLOB PRIMARY KEY)")
        yield db


def record(directory, campaign, payload, report, today):
    """Store only the first eligible check. Overlapping job IDs conservatively join rechecks."""
    if report.get("time_basis") != "clock_checked" or report["status"] not in ("checked", "attention"):
        return "skipped_time"
    mode = report["check"]
    rows = payload["approved" if mode == "queue" else "expected"]
    ids = {row["id"] for row in rows}
    if is_example(mode, rows):
        return "skipped_example"
    with ledger(directory, True) as db:
        salt, = db.execute("SELECT salt FROM local_key").fetchone()
        require(isinstance(salt, bytes) and len(salt) == 32)

        def tag(kind, value):
            return hmac.digest(salt, (kind + "/" + value).encode("ascii"), "sha256")

        batch = tag("campaign", campaign)
        jobs = [(tag(mode, key),) for key in ids]
        if db.execute("SELECT 1 FROM batches WHERE batch=?", (batch,)).fetchone():
            db.executemany("INSERT OR IGNORE INTO jobs VALUES (?)", jobs)
            return "already_counted"
        if any(db.execute("SELECT 1 FROM jobs WHERE job=?", job).fetchone() for job in jobs):
            # Reserve the key across both checks. A later delivery check for this
            # excluded batch must not look like another campaign on a new day.
            db.execute("INSERT INTO batches VALUES (?, NULL, 0)", (batch,))
            db.executemany("INSERT OR IGNORE INTO jobs VALUES (?)", jobs)
            return "overlapping_ids"
        db.execute("INSERT INTO batches VALUES (?, ?, ?)",
                   (batch, today.isoformat(), int(report["status"] == "attention")))
        db.executemany("INSERT INTO jobs VALUES (?)", jobs)
    return "recorded"


def activity(directory, today, draft=False):
    """Summarize the last 30 UTC dates, including today. Never send anything."""
    start = today - timedelta(days=29)
    with ledger(directory, False) as db:
        total, days, flagged = db.execute(
            "SELECT count(*), count(DISTINCT first_day), coalesce(sum(flagged), 0)"
            " FROM batches WHERE first_day BETWEEN ? AND ?",
            (start.isoformat(), today.isoformat()),
        ).fetchone()
    require(type(flagged) is int and 0 <= flagged <= total)
    summary = dict(status="local_only", retry_authorized=False, window_days=30,
                   campaigns=total, first_check_days=days, first_checks_needing_attention=flagged,
                   returned_on_different_campaign=days >= 2)
    if draft:
        if not total:
            summary["draft"] = "No recent eligible campaigns."
        else:
            stage = RETURN if days >= 2 else FIRST
            summary["draft"] = {
                "use": stage,
                "review_url": FORM,
                "warning": "Optional public GitHub issue. Choose the milestone yourself. "
                           "Your account and answers will be public. "
                           "Review first. Do not include any campaign data. Nothing has been sent.",
            }
    return summary
