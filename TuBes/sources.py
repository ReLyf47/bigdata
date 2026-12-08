"""Build the input fixture once, then extract it unchanged for each pipeline."""

import csv
import hashlib
import io
import json
import shutil
import zipfile
from collections import Counter
from pathlib import Path
from time import perf_counter
from zlib import crc32

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT.parent / "data" / "raw"
SNAPSHOT = ROOT / "runtime" / "source"
CSV_NAME = "us_accidents_sample.csv"
JSON_NAME = "nhtsa_api_live.json"
REPLAY_ROWS = 128


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def describe(path):
    if path.suffix == ".csv":
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            fields = next(reader)
            rows = sum(1 for _ in reader)
    else:
        records = json.loads(path.read_text(encoding="utf-8"))["Results"]
        fields = sorted({field for record in records for field in record})
        rows = len(records)
    return {
        "file": path.name, "rows": rows, "columns": len(fields),
        "fields": fields, "bytes": path.stat().st_size, "sha256": sha256(path),
    }


def prepare():
    """Freeze a deterministic sample plus a small real-record delivery replay."""
    SNAPSHOT.mkdir(parents=True, exist_ok=True)
    archive = ORIGINAL / "us-accidents.zip"
    temporary = SNAPSHOT / f"{CSV_NAME}.tmp"
    archive_rows = Counter()
    sampled_rows = Counter()
    replay = []
    with zipfile.ZipFile(archive) as zipped:
        member = zipped.getinfo("US_Accidents_March23.csv")
        with zipped.open(member) as raw, temporary.open("w", encoding="utf-8", newline="") as target:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
            header = next(reader)
            writer = csv.writer(target)
            writer.writerow(header)
            id_column = header.index("ID")
            time_column = header.index("Start_Time")
            for row in reader:
                year = row[time_column][:4]
                archive_rows[year] += 1
                if year in ("2020", "2021", "2022", "2023") and crc32(row[id_column].encode()) % 16 == 0:
                    writer.writerow(row)
                    sampled_rows[year] += 1
                    if len(replay) < REPLAY_ROWS:
                        replay.append(row)
            writer.writerows(replay)
    if sum(sampled_rows.values()) < 200_000 or len(replay) != REPLAY_ROWS:
        raise ValueError("Snapshot kecelakaan terlalu kecil untuk eksperimen")
    temporary.replace(SNAPSHOT / CSV_NAME)
    shutil.copyfile(ORIGINAL / JSON_NAME, SNAPSHOT / JSON_NAME)
    manifest = {
        "archive": {"file": archive.name, "csv_member": member.filename,
                    "member_crc32": f"{member.CRC:08x}", "rows_by_year": dict(archive_rows)},
        "sample": {"method": "Start_Time year 2020–2023; crc32(ID) % 16 == 0",
                   "rows_by_year_before_replay": dict(sampled_rows),
                   "replayed_original_rows": len(replay),
                   "sources": [describe(SNAPSHOT / CSV_NAME), describe(SNAPSHOT / JSON_NAME)]},
    }
    (SNAPSHOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def extract(source, filename, lake, expected):
    started = perf_counter()
    lake.mkdir(parents=True, exist_ok=True)
    target = lake / filename
    shutil.copyfile(SNAPSHOT / filename, target)
    metadata = describe(target)
    if metadata != expected:
        raise ValueError(f"Snapshot berbeda dari manifest: {target}")
    return target, {"source": source, "status": "ok", **metadata,
                    "seconds": round(perf_counter() - started, 6)}


def extract_etl_source1(lake, expected):
    return extract("Kaggle US Accidents (CSV)", CSV_NAME, lake, expected)


def extract_etl_source2(lake, expected):
    return extract("NHTSA Crash API (snapshot JSON)", JSON_NAME, lake, expected)


if __name__ == "__main__":
    manifest = prepare()
    print(json.dumps(manifest["sample"]["rows_by_year_before_replay"], indent=2))
