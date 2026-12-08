"""Run and compare the Week 10/11-inspired pipelines against a shared snapshot."""

import argparse
import csv
import gc
import json
import platform
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from zoneinfo import ZoneInfo

import etl
import sources
from verify import compare, rows, validate_warehouse, verify_raw

ROOT = sources.ROOT
RUNTIME = ROOT / "runtime"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def create_schema(conn):
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA cache_size = -24000")
    conn.execute("PRAGMA temp_store = FILE")
    conn.executescript((ROOT / "warehouse.sql").read_text(encoding="utf-8"))
    with (ROOT / "reference/nhtsa_states.csv").open(encoding="utf-8", newline="") as stream, conn:
        conn.executemany("INSERT INTO ref_state VALUES (?, ?, ?)", (
            (state["State"], state["NHTSA_State_Name"], int(state["NHTSA_State_ID"]))
            for state in csv.DictReader(stream)
        ))


def run_pipeline(method, database, manifest):
    started = perf_counter()
    lake = RUNTIME / "lake" / method
    expected_csv, expected_json = manifest["sample"]["sources"]
    files, extracts = zip(sources.extract_etl_source1(lake, expected_csv),
                          sources.extract_etl_source2(lake, expected_json))
    elapsed = {"extract": perf_counter() - started}
    details = {"extract": extracts}

    with closing(sqlite3.connect(database)) as conn:
        if method == "etl":
            started = perf_counter()
            dimensions, facts, details["transform"] = etl.transform(*files)
            elapsed["transform"] = perf_counter() - started
            started = perf_counter()
            create_schema(conn)
            with conn:
                etl.load(conn, dimensions, facts)
            elapsed["load"] = perf_counter() - started
            details["load"] = {"table": "fact_accident", "rows": len(facts), "columns": len(facts.columns)}
        else:
            import elt

            started = perf_counter()
            create_schema(conn)
            with conn:
                details["load"] = elt.load_raw(conn, *files)
            elapsed["load"] = perf_counter() - started
            started = perf_counter()
            with conn:
                details["transform"] = elt.transform(conn)
            elapsed["transform"] = perf_counter() - started

        details["load"].update(status="ok", seconds=round(elapsed["load"], 6))
        details["validation"] = validate_warehouse(conn)
        if method == "elt":
            details["raw_validation"] = verify_raw(conn, *files)

    elapsed["total"] = sum(elapsed.values())
    details["seconds"] = {phase: round(duration, 6) for phase, duration in elapsed.items()}
    details["database_bytes"] = database.stat().st_size
    return details


def analysis(database):
    statements = (ROOT / "analysis.sql").read_text(encoding="utf-8").strip().rstrip(";").split(";\n")
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        return {statement.strip().splitlines()[0].removeprefix("-- "): rows(conn, statement)
                for statement in statements}


def run(repetitions, evidence, prepare, methods):
    if prepare or not (sources.SNAPSHOT / "manifest.json").exists():
        sources.prepare()
    manifest = json.loads((sources.SNAPSHOT / "manifest.json").read_text(encoding="utf-8"))
    RUNTIME.mkdir(exist_ok=True)
    print("Snapshot siap. Menjalankan pipeline dan pemeriksaan.", flush=True)
    measurements = {method: [] for method in methods}
    comparisons = []
    with TemporaryDirectory(prefix="benchmark_", dir=RUNTIME) as scratch:
        databases = {method: Path(scratch) / f"{method}.sqlite" for method in methods}
        for round_number in range(1, repetitions + 1):
            order = methods if round_number % 2 else methods[::-1]
            for method in order:
                if databases[method].exists():
                    databases[method].unlink()
                try:
                    current = run_pipeline(method, databases[method], manifest)
                except Exception as error:
                    write_json(RUNTIME / "failure.json", {"method": method, "repetition": round_number,
                                                           "status": "failed", "error": str(error)})
                    raise
                current.update(repetition=round_number, benchmark_order=order.index(method) + 1)
                measurements[method].append(current)
                print(f"Putaran {round_number}/{repetitions} {method.upper()} "
                      f"{current['validation']['minimum_size']['rows']:,} baris "
                      f"dalam {current['seconds']['total']:.2f} detik", flush=True)
                gc.collect()
            if len(methods) == 2:
                comparisons.append(compare(databases["etl"], databases["elt"]))
        query_results = {method: analysis(database) for method, database in databases.items()}
        if len(methods) == 2 and query_results["etl"] != query_results["elt"]:
            raise ValueError("Hasil delapan query analitik berbeda antara ETL dan ELT")
        for method, database in databases.items():
            database.replace(RUNTIME / f"{method}.sqlite")

    summary = {method: {phase: round(median(run["seconds"][phase] for run in runs), 6)
                        for phase in ("extract", "transform", "load", "total")}
               for method, runs in measurements.items()}
    write_json(evidence / "benchmark.json", {
        "completed_at": datetime.now(ZoneInfo("Asia/Jakarta")).isoformat(timespec="seconds"),
        "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                        "pandas": etl.pd.__version__, "platform": platform.platform()},
        "input_snapshot": manifest,
        "runs": measurements, "median_seconds": summary, "row_by_row": comparisons,
    })
    write_json(evidence / "query_results.json", query_results)
    (RUNTIME / "failure.json").unlink(missing_ok=True)
    print(f"Bukti tersimpan di {evidence}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--prepare", action="store_true", help="Buat ulang snapshot dari arsip sumber")
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    parser.add_argument("--only", choices=("etl", "elt"), help="Jalankan satu pipeline untuk diagnosis")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs harus minimal 1")
    run(args.runs, args.evidence, args.prepare, (args.only,) if args.only else ("etl", "elt"))
