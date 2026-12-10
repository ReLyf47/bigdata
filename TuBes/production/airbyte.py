"""Run configured TuBes Airbyte connections and validate raw inputs."""

import argparse
import hashlib
import json
import os
import time
from contextlib import closing
from pathlib import Path

import requests
from production.postgres import connect

API = "https://api.airbyte.com/v1"
ROOT = Path(__file__).resolve().parents[1]


def request(method, path, **kwargs):
    token = requests.post(f"{API}/applications/token", json={
        "client_id": os.environ["AIRBYTE_CLIENT_ID"],
        "client_secret": os.environ["AIRBYTE_CLIENT_SECRET"],
        "grant_type": "client_credentials",
    }, timeout=30)
    token.raise_for_status()
    response = requests.request(method, f"{API}/{path}",
        headers={"Authorization": f"Bearer {token.json()['access_token']}"}, timeout=60, **kwargs)
    if not response.ok:
        details = response.text
        for name, value in os.environ.items():
            if any(word in name.upper() for word in ("SECRET", "PASSWORD", "TOKEN", "DB_URI", "DSN")) and value:
                details = details.replace(value, "[redacted]")
        for name, value in kwargs.get("json", {}).get("configuration", {}).items():
            if any(word in name.lower() for word in ("password", "secret", "token")) and isinstance(value, str):
                details = details.replace(value, "[redacted]")
        raise RuntimeError(f"Airbyte HTTP {response.status_code}: {details[:1500]}")
    return response.json()


def sync():
    config = json.loads((ROOT / "production/airbyte_config.json").read_text())
    connections = [config["csv"], config["json"]]
    destination = ROOT / "runtime/production"
    destination.mkdir(parents=True, exist_ok=True)
    run_key = os.environ.get("AIRFLOW_CTX_DAG_RUN_ID", "manual")
    fingerprint = hashlib.sha256((ROOT / "runtime/source/manifest.json").read_bytes()).hexdigest()
    checkpoint = destination / ("airbyte-" + hashlib.sha256(run_key.encode()).hexdigest()[:16] + ".json")
    state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {"fingerprint": fingerprint, "jobs": {}}
    if state["fingerprint"] != fingerprint:
        raise ValueError("Input snapshot changed during retry")
    evidence = []
    for connection in connections:
        started = time.monotonic()
        if connection not in state["jobs"]:
            job = request("POST", "jobs", json={"connectionId": connection, "jobType": "sync"})
            state["jobs"][connection] = job["jobId"]
            temporary = checkpoint.with_suffix(".tmp")
            temporary.write_text(json.dumps(state))
            temporary.replace(checkpoint)
        job_id = state["jobs"][connection]
        while time.monotonic() - started < 2400:
            job = request("GET", f"jobs/{job_id}")
            status = job["status"].lower()
            print(f"Airbyte job {job_id}: {status}", flush=True)
            if status == "succeeded":
                break
            if status in {"failed", "cancelled", "incomplete"}:
                raise RuntimeError(f"Airbyte job {job_id} {status}")
            time.sleep(20)
        else:
            raise TimeoutError(f"Airbyte job {job_id} belum selesai setelah 40 menit")
        evidence.append({"connection_id": connection, "job_id": job_id,
                         "status": status, "poll_seconds": time.monotonic() - started,
                         "start_time": job.get("startTime"), "duration": job.get("duration"),
                         "rows_synced": job.get("rowsSynced"), "bytes_synced": job.get("bytesSynced")})
    (destination / "airbyte_jobs.json").write_text(json.dumps(evidence, indent=2))
    with closing(connect()) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM tubes_raw.tubes_raw_raw__stream_tubes_accidents")
        csv_rows = cur.fetchone()[0]
        cur.execute("""SELECT sum(jsonb_array_length(_airbyte_data->'Results'))
            FROM tubes_raw.tubes_raw_raw__stream_tubes_nhtsa""")
        json_rows = cur.fetchone()[0]
    manifest = json.loads((ROOT / "runtime/source/manifest.json").read_text())
    expected = [item["rows"] for item in manifest["sample"]["sources"]]
    if [csv_rows, json_rows] != expected:
        raise ValueError(f"Jumlah raw Airbyte berbeda dari snapshot: {[csv_rows, json_rows]} vs {expected}")
    destination = ROOT / "runtime/production"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "airbyte.json").write_text(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["sync"])
    parser.parse_args()
    sync()
