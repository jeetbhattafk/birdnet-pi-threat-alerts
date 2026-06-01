"""Monitor BirdNET-Pi detections and trigger priority/noise-aware alerts.

This script is designed to run beside an existing BirdNET-Pi installation on a
Raspberry Pi. It reads the newest detection from the configured SQLite database,
classifies its priority, analyses the associated audio clip with FFmpeg, logs the
result, and sends email alerts for configured priorities.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config_loader import load_json
from noise_filter import classify_noise_reliability, get_mean_volume_db
from notifier import EmailConfig, send_email_alert
from priority_engine import classify_priority


@dataclass
class Detection:
    detection_id: str
    timestamp: str
    species: str
    scientific_name: str
    confidence: float
    audio_path: str


def _coerce_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _first_present(row: sqlite3.Row, names: list[str], default: Any = "") -> Any:
    keys = set(row.keys())
    for name in names:
        if name in keys:
            return row[name]
    return default


def _find_audio_file(audio_hint: str, search_dirs: list[str]) -> str:
    """Resolve an audio clip path from a database value or search directories."""
    if not audio_hint:
        return ""

    candidate = Path(audio_hint).expanduser()
    if candidate.exists():
        return str(candidate.resolve())

    filename = candidate.name
    if not filename:
        return ""

    for directory in search_dirs:
        root = Path(directory).expanduser()
        if not root.exists():
            continue
        matches = list(root.rglob(filename))
        if matches:
            return str(matches[0].resolve())

    return audio_hint


def read_latest_detection(db_path: str, query: str, column_map: dict[str, str], audio_search_dirs: list[str]) -> Detection | None:
    """Read the most recent BirdNET-Pi detection using a configurable SQL query."""
    database = Path(db_path).expanduser()
    if not database.exists():
        raise FileNotFoundError(f"BirdNET-Pi database not found: {database}")

    with sqlite3.connect(str(database)) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(query).fetchone()

    if row is None:
        return None

    # Use configured column names first, then fall back to common alternatives.
    detection_id = str(_first_present(row, [column_map.get("id", "id"), "rowid", "ID", "id"], ""))
    species = str(_first_present(row, [column_map.get("species", "species"), "Com_Name", "common_name", "common", "Species", "species"], "Unknown"))
    scientific_name = str(_first_present(row, [column_map.get("scientific_name", "scientific_name"), "Sci_Name", "scientific", "scientific_name"], ""))
    confidence = _coerce_float(_first_present(row, [column_map.get("confidence", "confidence"), "Confidence", "confidence", "score", "Score"], 0.0))
    timestamp = str(_first_present(row, [column_map.get("timestamp", "timestamp"), "timestamp", "DateTime", "datetime", "date", "Date"], datetime.now(timezone.utc).isoformat()))
    audio_hint = str(_first_present(row, [column_map.get("audio_path", "audio_path"), "audio_path", "File_Name", "filename", "file", "clip_path"], ""))
    audio_path = _find_audio_file(audio_hint, audio_search_dirs)

    if not detection_id:
        detection_id = f"{timestamp}:{species}:{confidence}"

    return Detection(
        detection_id=detection_id,
        timestamp=timestamp,
        species=species,
        scientific_name=scientific_name,
        confidence=confidence,
        audio_path=audio_path,
    )


def ensure_csv_header(csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    if csv_path.exists():
        return
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "processed_utc",
            "detection_id",
            "detection_timestamp",
            "species",
            "scientific_name",
            "confidence",
            "priority",
            "noise_db",
            "reliability",
            "audio_path",
            "alert_sent",
        ])


def append_csv(csv_path: Path, event: dict) -> None:
    ensure_csv_header(csv_path)
    with csv_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            event.get("processed_utc", ""),
            event.get("detection_id", ""),
            event.get("timestamp", ""),
            event.get("species", ""),
            event.get("scientific_name", ""),
            event.get("confidence", ""),
            event.get("priority", ""),
            event.get("noise_db", ""),
            event.get("reliability", ""),
            event.get("audio_path", ""),
            event.get("alert_sent", False),
        ])


def build_event(detection: Detection, rules: dict, ffmpeg_bin: str) -> dict:
    priority = classify_priority(detection.species, detection.confidence, rules)
    noise_db = get_mean_volume_db(detection.audio_path, ffmpeg_bin=ffmpeg_bin) if detection.audio_path else None
    reliability = classify_noise_reliability(detection.confidence, noise_db)

    return {
        "processed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "detection_id": detection.detection_id,
        "timestamp": detection.timestamp,
        "species": detection.species,
        "scientific_name": detection.scientific_name,
        "confidence": round(detection.confidence, 4),
        "priority": priority,
        "noise_db": None if noise_db is None else round(noise_db, 2),
        "reliability": reliability,
        "audio_path": detection.audio_path,
        "alert_sent": False,
    }


def print_event(event: dict) -> None:
    print(
        " | ".join(
            [
                f"{event['processed_utc']}",
                f"species={event['species']}",
                f"conf={event['confidence']}",
                f"priority={event['priority']}",
                f"noise_db={event['noise_db']}",
                f"reliability={event['reliability']}",
                f"alert_sent={event['alert_sent']}",
            ]
        ),
        flush=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="BirdNET-Pi priority and noise-aware alert monitor")
    parser.add_argument("--config", default="config/monitor_config.json", help="Path to monitor configuration JSON")
    parser.add_argument("--rules", default="config/priority_rules.json", help="Path to priority rules JSON")
    parser.add_argument("--email-config", default="config/email_config.json", help="Path to email configuration JSON")
    parser.add_argument("--db", default=None, help="Override BirdNET-Pi SQLite database path")
    parser.add_argument("--once", action="store_true", help="Process only the latest detection once")
    parser.add_argument("--dry-run", action="store_true", help="Do not send real email; print what would happen")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    config_path = (repo_root / args.config).resolve() if not Path(args.config).is_absolute() else Path(args.config)
    rules_path = (repo_root / args.rules).resolve() if not Path(args.rules).is_absolute() else Path(args.rules)
    email_path = (repo_root / args.email_config).resolve() if not Path(args.email_config).is_absolute() else Path(args.email_config)

    monitor_config = load_json(config_path)
    rules = load_json(rules_path)
    email_config = EmailConfig.from_dict(load_json(email_path)) if email_path.exists() else EmailConfig(False, "", 465, "", None, [])

    db_path = args.db or monitor_config["database_path"]
    poll_interval = int(monitor_config.get("poll_interval_seconds", 5))
    alert_priorities = set(monitor_config.get("alert_priorities", ["HIGH"]))
    min_alert_interval = int(monitor_config.get("min_alert_interval_seconds", 30))
    ffmpeg_bin = str(monitor_config.get("ffmpeg_bin", "ffmpeg"))
    audio_search_dirs = list(monitor_config.get("audio_search_dirs", []))
    detection_query = str(monitor_config.get("detection_query", "SELECT * FROM detections ORDER BY id DESC LIMIT 1"))
    column_map = dict(monitor_config.get("column_map", {}))
    log_csv_path = Path(monitor_config.get("log_csv_path", "logs/alerts.csv"))
    if not log_csv_path.is_absolute():
        log_csv_path = repo_root / log_csv_path

    last_seen_id: str | None = None
    last_alert_time = 0.0

    print("BirdNET-Pi priority monitor started.", flush=True)
    print(f"Database: {db_path}", flush=True)
    print(f"CSV log: {log_csv_path}", flush=True)

    while True:
        try:
            detection = read_latest_detection(db_path, detection_query, column_map, audio_search_dirs)
            if detection is None:
                print("No detections found yet.", flush=True)
            elif detection.detection_id != last_seen_id:
                last_seen_id = detection.detection_id
                event = build_event(detection, rules, ffmpeg_bin)

                should_alert = (
                    event["priority"] in alert_priorities
                    and event["reliability"] != "SUPPRESS_NOISY_DETECTION"
                    and (time.time() - last_alert_time) >= min_alert_interval
                )

                if should_alert:
                    event["alert_sent"] = send_email_alert(email_config, event, dry_run=args.dry_run)
                    if event["alert_sent"]:
                        last_alert_time = time.time()

                append_csv(log_csv_path, event)
                print_event(event)

        except KeyboardInterrupt:
            print("Monitor stopped by user.", flush=True)
            return 0
        except Exception as exc:  # keep long-running prototype alive during field testing
            print(f"ERROR: {exc}", file=sys.stderr, flush=True)

        if args.once:
            break
        time.sleep(poll_interval)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
