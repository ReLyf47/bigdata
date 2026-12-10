"""Retry must reuse successful Airbyte jobs after a database outage."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from production import airbyte


class AirbyteRetryTest(unittest.TestCase):
    def test_database_outage_does_not_create_duplicate_sync(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "production").mkdir()
            (root / "runtime/source").mkdir(parents=True)
            (root / "production/airbyte_config.json").write_text(json.dumps({"csv": "csv", "json": "json"}))
            (root / "runtime/source/manifest.json").write_text("{}")
            created = []

            def request(method, path, **kwargs):
                if method == "POST":
                    created.append(kwargs["json"]["connectionId"])
                    return {"jobId": len(created)}
                return {"status": "succeeded"}

            with patch.object(airbyte, "ROOT", root), patch.object(airbyte, "request", side_effect=request), patch.object(airbyte, "connect", side_effect=ConnectionError("database unavailable")):
                for _ in range(2):
                    with self.assertRaises(ConnectionError):
                        airbyte.sync()
                self.assertEqual(created, ["csv", "json"])
                self.assertEqual(len(json.loads((root / "runtime/production/airbyte_jobs.json").read_text())), 2)
                (root / "runtime/source/manifest.json").write_text('{"changed": true}')
                with self.assertRaisesRegex(ValueError, "snapshot changed"):
                    airbyte.sync()
                self.assertEqual(created, ["csv", "json"])


if __name__ == "__main__":
    unittest.main()
