#!/usr/bin/env python3
import datetime
import os
import sys
from pathlib import Path
import pandas as pd

FIXTURES_FILE = Path("data/processed/updated_fixtures_with_odds.csv")

# Run the pipeline when a kick-off is between 45 and 75 minutes away.
# The workflow polls every 15 minutes, so a dropped tick is covered by the next.
WINDOW_START_MIN = 45
WINDOW_END_MIN = 75


def set_output(name: str, value: str) -> None:
    """Set a GitHub Actions step output (modern syntax).

    Falls back to printing for local runs where GITHUB_OUTPUT isn't set.
    """
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a") as f:
            f.write(f"{name}={value}\n")
    else:
        # Local run — just print so the developer sees it
        print(f"[local] {name}={value}")


def get_uk_tz():
    try:
        import zoneinfo
        return zoneinfo.ZoneInfo("Europe/London")
    except Exception:
        import pytz
        return pytz.timezone("Europe/London")


def main():
    if not FIXTURES_FILE.exists():
        set_output("should_run", "false")
        print("[check] Fixture file not found – skipping.")
        sys.exit(0)

    df = pd.read_csv(FIXTURES_FILE, low_memory=False)
    if "Date" not in df.columns:
        set_output("should_run", "false")
        print("[check] No 'Date' column – skipping.")
        sys.exit(0)

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    window_start = now_utc + datetime.timedelta(minutes=WINDOW_START_MIN)
    window_end = now_utc + datetime.timedelta(minutes=WINDOW_END_MIN)
    uk_tz = get_uk_tz()

    for _, row in df.iterrows():
        try:
            kickoff_naive = pd.to_datetime(row["Date"])

            # Fixture times are UK local time (Europe/London) -> convert to UTC
            kickoff_uk = kickoff_naive.tz_localize(uk_tz)
            kickoff_utc = kickoff_uk.astimezone(datetime.timezone.utc)
        except Exception:
            continue

        if window_start <= kickoff_utc <= window_end:
            print(
                f"[check] Match imminent: {row.get('HomeTeam','?')} vs "
                f"{row.get('AwayTeam','?')} at {kickoff_utc} "
                f"(window {window_start:%H:%M}-{window_end:%H:%M} UTC)"
            )
            set_output("should_run", "true")
            sys.exit(0)

    print(
        f"[check] No kick-offs between {window_start:%H:%M} and "
        f"{window_end:%H:%M} UTC – skipping pipeline."
    )
    set_output("should_run", "false")
    sys.exit(0)


if __name__ == "__main__":
    main()
