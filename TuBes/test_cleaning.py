"""Check repair paths that do not all occur in the frozen experiment input."""

import csv
import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import elt
import etl
from run import create_schema
from verify import compare, verify_raw


class CleaningTest(unittest.TestCase):
    def test_raw_replay_and_repairs_match(self):
        start = "2020-01-01 08:00:00"
        end = "2020-01-01 09:00:00"
        crashes = [
            (f"A-{i}", "AL", "2", start, end, str(1 + i % 3), str(48 + i), "Clear")
            for i in range(1, 8)
        ]
        crashes.extend([
            ("A-8", "CA", "4", "2020-01-01T08:00:00.9", "", "", "", ""),
            ("A-9", "AL", "3", start, "2020-01-01 07:00:00", "99", "130", "Light Rain"),
            ("A-10", "AL", "3", "2020-02-30 08:00:00", end, "1", "49", "Snow"),
            crashes[0],
        ])
        api_case = {"State": 1, "St_Case": 10001, "Fatals": 2,
                    "CrashDate": "/Date(1577847480000+0000)/"}
        sentinel = {**api_case, "St_Case": 10002, "CrashDate": "/Date(-62135596800000+0000)/"}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            csv_path, json_path = root / "crashes.csv", root / "nhtsa.json"
            with csv_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(etl.SOURCE_COLUMNS)
                writer.writerows(crashes)
            json_path.write_text(json.dumps({"Results": [api_case, api_case, sentinel]}), encoding="utf-8")
            etl_db, elt_db = root / "etl.sqlite", root / "elt.sqlite"

            dimensions, facts, etl_audit = etl.transform(csv_path, json_path)
            with closing(sqlite3.connect(etl_db)) as conn:
                create_schema(conn)
                with conn:
                    etl.load(conn, dimensions, facts)
            with closing(sqlite3.connect(elt_db)) as conn:
                create_schema(conn)
                with conn:
                    elt.load_raw(conn, csv_path, json_path)
                with conn:
                    elt_audit = elt.transform(conn)
                self.assertEqual(verify_raw(conn, csv_path, json_path)["csv_rows_compared"], 11)
                self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
                lookup = "SELECT duration_min, weather_key, nhtsa_fatal_cases, nhtsa_fatalities, nhtsa_fatalities_per_case FROM fact_accident WHERE accident_id = ?"
                self.assertEqual(conn.execute(lookup, ("A-8",)).fetchone(), (0.0, 0, None, None, None))
                self.assertEqual(conn.execute(lookup, ("A-9",)).fetchone(), (0.0, 3, 1, 2, 2.0))

            self.assertEqual(compare(etl_db, elt_db)["rows_matched"], 9)
            for audit in (etl_audit, elt_audit):
                self.assertEqual(audit["kaggle_duplicate_ids"], 1)
                self.assertEqual(audit["kaggle_invalid_required"], 1)
                self.assertEqual(audit["nhtsa_duplicate_keys"], 1)
                self.assertEqual(audit["nhtsa_invalid_required"], 1)
                self.assertEqual(audit["end_time_repaired_rows"], 2)
                for field in ("distance", "temperature"):
                    self.assertEqual(audit[f"{field}_imputed_rows"], 1)
                    self.assertEqual(audit[f"{field}_iqr_clipped_rows"], 1)


if __name__ == "__main__":
    unittest.main()
