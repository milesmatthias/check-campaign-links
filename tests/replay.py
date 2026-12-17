"""Compare local checks on invented records modeled on public incidents. No network."""
from datetime import datetime, timedelta, timezone
from copy import deepcopy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "check-campaign-links"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL / "scripts"))
import audit_queue
import check


def synthetic():
    start = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)
    rows = []
    queue = []
    for i in range(1, 64):
        rid = f"S{i:02}"
        target = "https://example.org/news/" + rid.lower() + "?utm_source=x&utm_campaign=winter"
        a = dict(id=rid, account="brand_x", provider="x", at=(start + timedelta(hours=2 * i)).isoformat(),
               text="New edition " + rid + ".\n\nHere is the release schedule.")
        if i in [9, 36, 50, 53, 56, 59, 60, 63]:
            a.update(text="Read edition " + rid + " " + target, url=target)
        q = dict(id=rid, integration={"id": "brand_x", "providerIdentifier": "x"}, state="QUEUE",
               publishDate=a["at"], content=a["text"])
        if i in [9, 36]:
            q["content"] = q["content"].replace(target, "").strip()
        elif 1 <= i <= 27:
            q["content"] = q["content"].replace("\n\n", " ")
        rows.append(a)
        queue.append(q)
    return {"as_of": "2026-12-17T11:00:00Z", "approved": rows, "response": {"posts": queue[::-1]}}


def study(data):
    byid = {p["id"]: p for p in data["response"]["posts"]}
    a = [row["id"] for row in data["approved"] if row.get("url") and row["url"] not in byid[row["id"]]["content"]]
    b = [row["id"] for row in data["approved"] if row["text"] != byid[row["id"]]["content"]]
    report = audit_queue.evaluate(data)
    return {"missing_url_by_substring": a, "exact_text_difference": b, "checker": report}


def stress_test(data):
    stress = deepcopy(data)
    saved = {p["id"]: p for p in stress["response"]["posts"]}
    saved["S41"]["integration"]["providerIdentifier"] = "youtube"
    saved["S42"]["integration"]["id"] = "other_x"
    saved["S43"]["publishDate"] = "2026-12-23T02:00:00Z"
    saved["S44"]["state"] = "DRAFT"
    saved["S45"]["publishDate"] = datetime.fromisoformat(saved["S45"]["publishDate"]).astimezone(timezone(timedelta(hours=-5))).isoformat()
    saved["S50"]["content"] = saved["S50"]["content"] + "#wrong"
    saved["S53"]["content"] = saved["S53"]["content"].replace("utm_campaign", "utm\\_campaign")
    stress["approved"][46]["text"] = "Item\u00a0release"
    saved["S47"]["content"] = "Item&nbsp;release"
    return stress


def replay():
    data = synthetic()
    base = study(data)
    assert (len(base["missing_url_by_substring"]), len(base["exact_text_difference"])) == (2, 28)
    assert base["checker"]["counts"] == {"match": 35, "review": 0, "hold": 28}
    stress = stress_test(data)
    more = study(stress)
    assert more["checker"]["counts"] == {"match": 28, "review": 2, "hold": 33}
    assert len(more["exact_text_difference"]) == 31 and len(more["missing_url_by_substring"]) == 3
    history = {}
    for version in check.RULES["postiz"]:
        test = {"check": "plan", "route": {"service": "postiz", "deployment": "self_hosted", "stripping": "on", "version": version},
              "posts": [{"id": "article", "format": "x_article", "link": "link"}, {"id": "reply", "format": "x_reply", "link": "link_only"},
                       {"id": "comment", "format": "linkedin_comment", "link": "link_with_underscore"}]}
        r = check.plan(test)
        history[version] = r["rows_by_reason"]
    return {"method": "Invented public-incident analogues and eight deliberately selected changes, not product usage.",
            "reported_mix": base, "stress": more, "historical_policy_replay": history}


if __name__ == "__main__":
    if sys.argv[1:] == ["--input"]:
        print(json.dumps(synthetic(), indent=2))
    else:
        print(json.dumps(replay(), indent=2))
