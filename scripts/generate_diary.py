#!/usr/bin/env python3
"""CLI script to manually generate a diary entry for a specific date."""
import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.database import init_db
from app.diary import generate_diary_for_date

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def main():
    parser = argparse.ArgumentParser(description="Generate diary entry for a date")
    parser.add_argument("date", help="Date in YYYY-MM-DD format")
    parser.add_argument("--force", action="store_true", help="Regenerate even if already exists")
    args = parser.parse_args()

    settings.ensure_dirs()
    init_db()

    success = generate_diary_for_date(args.date, force=args.force)
    if success:
        print(f"Diary for {args.date} generated successfully")
        md_path = Path(settings.diary_dir) / f"{args.date}.md"
        if md_path.exists():
            print(f"File: {md_path}")
    else:
        print(f"Failed to generate diary for {args.date}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
