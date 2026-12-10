"""Week 10 ETL with Apache Beam DirectRunner and PostgreSQL."""

import argparse
import json
import logging
from pathlib import Path
from time import perf_counter

import apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions

import etl
import sources


LOGGER = logging.getLogger(__name__)
EXTRACTORS = {sources.CSV_NAME: sources.extract_etl_source1, sources.JSON_NAME: sources.extract_etl_source2}


class ExtractSource(beam.DoFn):
    def __init__(self, lake):
        self.lake = lake

    def process(self, expected):
        path, details = EXTRACTORS[expected["file"]](self.lake, expected)
        LOGGER.info("EXTRACT %s | %s rows × %s columns | %s bytes | %.3f s",
                    details["source"], details["rows"], details["columns"], details["bytes"], details["seconds"])
        yield "snapshot", (str(path), details)


class CleanAndJoin(beam.DoFn):
    def process(self, snapshot):
        _, extracted = snapshot
        raw = {details["file"]: (Path(path), details) for path, details in extracted}
        csv_path, csv_details = raw[sources.CSV_NAME]
        json_path, json_details = raw[sources.JSON_NAME]
        started = perf_counter()
        dimensions, facts, audit = etl.transform(csv_path, json_path)
        seconds = round(perf_counter() - started, 6)
        LOGGER.info("TRANSFORM | %s rows × %s columns | %.3f s", len(facts), len(facts.columns), seconds)
        yield dimensions, facts, {"extract": [csv_details, json_details],
                                  "transform": {"seconds": seconds, **audit}}


class WritePostgres(beam.DoFn):
    def process(self, batch):
        from production.postgres import load_etl

        dimensions, facts, evidence = batch
        started = perf_counter()
        validation = load_etl(dimensions, facts, evidence["extract"])
        seconds = round(perf_counter() - started, 6)
        evidence["load"] = {"status": "ok", "schema": "tubes_etl", "table": "fact_accident",
                            "rows": len(facts), "columns": len(facts.columns), "seconds": seconds}
        evidence["validation"] = validation
        LOGGER.info("LOAD tubes_etl.fact_accident | %s rows | %.3f s", len(facts), seconds)
        yield json.dumps(evidence, indent=2, allow_nan=False)


def run(work_dir):
    manifest = json.loads((sources.SNAPSHOT / "manifest.json").read_text(encoding="utf-8"))
    work_dir = work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    with beam.Pipeline(options=PipelineOptions(["--runner=DirectRunner"])) as pipeline:
        (
            pipeline
            | "Snapshots" >> beam.Create(manifest["sample"]["sources"])
            | "Extract unchanged sources to data lake" >> beam.ParDo(ExtractSource(work_dir / "lake"))
            | "Collect shared snapshot" >> beam.GroupByKey()
            # Global IQR and min/max use the full fixed snapshot.
            | "Clean, enrich and engineer features" >> beam.ParDo(CleanAndJoin())
            | "Validate and load into PostgreSQL" >> beam.ParDo(WritePostgres())
            | "Save pipeline evidence" >> beam.io.WriteToText(str(work_dir / "beam_etl.json"),
                                                             shard_name_template="", num_shards=1)
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=sources.ROOT / "runtime/production/etl")
    parser.add_argument("--prepare", action="store_true", help="Regenerate the common source snapshot")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.prepare:
        sources.prepare()
    run(args.work_dir)
