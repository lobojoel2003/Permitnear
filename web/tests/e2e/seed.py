"""Load the end-to-end test database from a snapshot of real notices.

The snapshot was taken on 2026-12-16. Every date is shifted by the days
since then, so the comment periods are still open whenever the tests run.

Usage: DATABASE_URL=... python tests/e2e/seed.py   (needs the permitnear CLI)
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
SNAPSHOT_DAY = date(2026, 12, 16)
DATE_FIELDS = ("published_on", "comment_start", "comment_deadline", "hearing_on", "issued_on")


def run(*args: str) -> None:
    print("+ permitnear", *args, flush=True)
    subprocess.run(["permitnear", *args], check=True)


def main() -> int:
    shift = timedelta(days=(date.today() - SNAPSHOT_DAY).days)
    notices = json.loads((HERE / "seed-notices.json").read_text(encoding="utf-8"))
    for notice in notices:
        for field in DATE_FIELDS:
            if notice.get(field):
                notice[field] = (date.fromisoformat(notice[field]) + shift).isoformat()
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(notices, tmp)
    run("migrate")
    run("import", tmp.name)
    run("load-schools", "--source", str(HERE / "seed-sites.csv"))
    run("load-population", "--source", str(HERE / "seed-population.csv"))
    Path(tmp.name).unlink()
    return 0


if __name__ == "__main__":
    sys.exit(main())
