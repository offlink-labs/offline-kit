#!/usr/bin/env python3
"""Validate and query local consular/emergency records without network access."""
import argparse
import datetime as dt
import json
import re
import sys
import os
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "config" / "travel-records.json"
PHONE = re.compile(r"^\+[1-9][0-9]{6,14}$")
COUNTRY = re.compile(r"^[A-Z]{2}$")
TYPES = {"embassy", "consulate", "emergency"}
SHORT_CODE = re.compile(r"^[0-9]{2,6}$")
MAX_VERIFICATION_WINDOW = dt.timedelta(days=90)


def timestamp(value, label):
    if not isinstance(value, str): raise ValueError(f"{label} must be ISO-8601 text with timezone")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timezone required")
        return parsed
    except ValueError as exc: raise ValueError(f"{label} must be ISO-8601 text with timezone") from exc


def is_current(record, now):
    return timestamp(record["verified_at"], "verified_at") <= now < timestamp(record["valid_until"], "valid_until")


def validate(data):
    if not isinstance(data, dict) or data.get("schema_version") != 1 or set(data) != {"schema_version", "records"}:
        raise ValueError("expected travel schema_version 1 with records")
    if not isinstance(data["records"], list): raise ValueError("records must be a list")
    required = {"country_code", "city", "name", "type", "address", "phone_e164", "source_url", "verified_at", "valid_until", "notes"}
    optional = {"emergency_short_code"}
    records = []
    for record in data["records"]:
        if not isinstance(record, dict) or not required <= set(record) <= required | optional: raise ValueError("record fields do not match schema")
        if not COUNTRY.fullmatch(record["country_code"]): raise ValueError("country_code must be ISO 3166-1 alpha-2")
        if record["type"] not in TYPES: raise ValueError("type must be embassy, consulate, or emergency")
        if not PHONE.fullmatch(record["phone_e164"]): raise ValueError("phone_e164 must be E.164")
        if "emergency_short_code" in record and not SHORT_CODE.fullmatch(record["emergency_short_code"]):
            raise ValueError("emergency_short_code must contain 2-6 digits")
        url = urlparse(record["source_url"])
        if url.scheme != "https" or not url.hostname or url.username or url.password: raise ValueError("source_url must be credential-free HTTPS")
        verified, valid = timestamp(record["verified_at"], "verified_at"), timestamp(record["valid_until"], "valid_until")
        if valid <= verified: raise ValueError("valid_until must be later than verified_at")
        if valid - verified > MAX_VERIFICATION_WINDOW:
            raise ValueError("valid_until may be no more than 90 days after verified_at")
        if any(not isinstance(record[key], str) or not record[key].strip() for key in required - {"country_code", "type"}):
            raise ValueError("record text fields must be non-empty")
        records.append(record)
    return records


def load_records(path):
    return validate(json.loads(Path(path).read_text()))


def write_records(path, records):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps({"schema_version": 1, "records": records}, indent=2) + "\n")
    os.replace(temporary, path)


def status(records, now):
    current = [record for record in records if is_current(record, now)]
    stale = len(records) - len(current)
    print(f"CURRENT: {len(current)} | STALE: {stale}")
    for record in records:
        verified = timestamp(record["verified_at"], "verified_at")
        age = (now - verified).days
        label = "CURRENT" if record in current else "STALE"
        expiry_days = (timestamp(record["valid_until"], "valid_until") - now).days
        if verified > now:
            age_text = "verification timestamp is in the future"
            action = "Check the clock and verify against the official source before use."
        else:
            age_text = f"verified {age} day(s) ago"
            action = "Refresh from the official source before use." if label == "STALE" or expiry_days <= 30 else "Refresh before the stated validity date."
        print(f"{label}: {record['country_code']}/{record['city']} | {age_text} | expires in {expiry_days} day(s) | {record['source_url']} | {action}")
    return 0 if current else 1


def display_record(record, now):
    item = dict(record)
    verified = timestamp(record["verified_at"], "verified_at")
    valid = timestamp(record["valid_until"], "valid_until")
    current = verified <= now < valid
    item["provenance"] = {
        "verification_age_days": (now - verified).days,
        "expiry_state": "current" if current else "stale",
        "refresh_action": "Refresh from the official source before use." if not current or (valid - now).days <= 30 else "Refresh before the stated validity date.",
    }
    return item


def main():
    parser = argparse.ArgumentParser(description="Offline consular and emergency record registry")
    parser.add_argument("command", choices=("validate", "query", "status", "import"))
    parser.add_argument("--input", type=Path, default=DEFAULT)
    parser.add_argument("--country")
    parser.add_argument("--city")
    parser.add_argument("--output", type=Path, default=DEFAULT)
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        records = load_records(args.input)
        now = dt.datetime.now(dt.timezone.utc)
        if args.command == "import":
            if args.output.exists() and not args.replace:
                raise ValueError("refusing to overwrite existing registry; use --replace")
            write_records(args.output, records)
            print(f"IMPORTED: {args.output} ({len(records)} record(s))"); return 0
        if args.command == "validate":
            print(f"VALID: {args.input} ({len(records)} record(s))"); return 0
        if args.command == "status": return status(records, now)
        matches = [r for r in records if (not args.country or r["country_code"] == args.country.upper()) and (not args.city or args.city.casefold() in r["city"].casefold())]
        current = [r for r in matches if is_current(r, now)]
        if not current:
            print("No current verified records. Confirm official sources before travel."); return 1
        print(json.dumps([display_record(record, now) for record in current], indent=2)); return 0
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print("ERROR:", error, file=sys.stderr); return 1


if __name__ == "__main__": sys.exit(main())
