"""Provision the TuBes ETL and ELT dashboards in an initialized local Apache Superset instance."""

import json
import os
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from superset.app import create_app
from superset.extensions import db


VIEW = "dashboard_accidents"
RUNTIME_DIR = Path(__file__).resolve().parents[1] / "runtime"
PIPELINES = [
    {
        "key": "etl",
        "slug": "tubes-mobilitas-etl",
        "name": "Kecelakaan Lalu Lintas AS — ETL",
        "database_name": "TuBes · Warehouse ETL",
        "dataset_name": "dashboard_accidents_etl",
        "postgres_schema": "tubes_etl",
        "sqlite_file": "etl.sqlite",
        "sqlite_env": "TUBES_WAREHOUSE_ETL",
        "description": (
            "Dashboard pipeline ETL (Airflow -> Apache Beam -> Supabase tubes_etl.dashboard_accidents). "
            "Eksplorasi sampel US Accidents (2020–2023). Tingkat dampak 1–4 mengikuti kategori gangguan lalu lintas."
        ),
    },
    {
        "key": "elt",
        "slug": "tubes-mobilitas-elt",
        "name": "Kecelakaan Lalu Lintas AS — ELT",
        "database_name": "TuBes · Warehouse ELT",
        "dataset_name": "dashboard_accidents_elt",
        "postgres_schema": "tubes_elt",
        "sqlite_file": "elt.sqlite",
        "sqlite_env": "TUBES_WAREHOUSE_ELT",
        "description": (
            "Dashboard pipeline ELT (Airflow -> Airbyte Cloud -> dbt -> Supabase tubes_elt.dashboard_accidents). "
            "Eksplorasi sampel US Accidents (2020–2023). Tingkat dampak 1–4 mengikuti kategori gangguan lalu lintas."
        ),
    },
]
LEGACY_SLUG = "tubes-mobilitas"
METRICS = {
    "Jumlah kecelakaan": ("COUNT(*)", ",.0f"),
    "Durasi rata-rata": ("AVG(duration_min)", ",.1f"),
    "Proporsi tingkat 4": ("AVG(CASE WHEN severity = 4 THEN 1.0 ELSE 0.0 END)", ".1%"),
}
FILTERS = {"crash_year": "Tahun", "state_code": "Negara bagian", "severity": "Tingkat dampak"}
COUNT = "Jumlah kecelakaan"
TIMESERIES = {"metrics": [COUNT], "groupby": [], "show_legend": False, "y_axis_format": ",.0f"}
CHART_ROWS = [
    [
        ("Total kecelakaan", "big_number_total", 4, 18, {"metric": COUNT}),
        ("Rata-rata durasi (menit)", "big_number_total", 4, 18, {"metric": "Durasi rata-rata"}),
        ("Persentase tingkat 4", "big_number_total", 4, 18, {"metric": "Proporsi tingkat 4"}),
    ],
    [
        ("Tren kecelakaan bulanan", "echarts_timeseries_line", 7, 38, {
            **TIMESERIES, "x_axis": "crash_date", "time_grain_sqla": "P1M", "area": True,
            "x_axis_time_format": "%b %Y", "tooltip_time_format": "%B %Y",
        }),
        ("Distribusi tingkat dampak", "pie", 5, 38, {
            "groupby": ["severity"], "metric": COUNT, "donut": True,
            "show_legend": True, "show_labels": True, "label_type": "key_percent",
            "sort_by_metric": True, "number_format": ",.0f",
        }),
    ],
    [
        ("10 negara bagian dengan jumlah kecelakaan tertinggi", "echarts_timeseries_bar", 12, 44, {
            **TIMESERIES, "x_axis": "state_code", "orientation": "horizontal",
            "row_limit": 10, "order_desc": True, "sort_series_type": "sum",
            "x_axis_sort": COUNT, "x_axis_sort_asc": False,
        }),
    ],
]


def warehouse_connection(spec):
    backend = os.environ.get("TUBES_DASHBOARD_BACKEND", "postgres")
    if backend == "sqlite":
        warehouse = Path(os.environ.get(spec["sqlite_env"], RUNTIME_DIR / spec["sqlite_file"])).resolve(strict=True)
        return f"sqlite:///{warehouse.as_uri()}?mode=ro&uri=true", None
    if backend != "postgres":
        raise SystemExit("TUBES_DASHBOARD_BACKEND harus postgres atau sqlite.")

    dsn = os.environ.get("TUBES_DASHBOARD_PG_DSN")
    if not dsn:
        raise SystemExit("Isi TUBES_DASHBOARD_PG_DSN untuk warehouse PostgreSQL.")
    try:
        url = make_url(dsn)
    except (ArgumentError, ValueError):
        raise SystemExit("Format TUBES_DASHBOARD_PG_DSN tidak valid.") from None
    if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg2"}:
        raise SystemExit("TUBES_DASHBOARD_PG_DSN harus menggunakan PostgreSQL dengan psycopg2.")

    url = url.set(drivername="postgresql+psycopg2")
    if "connect_timeout" not in url.query:
        url = url.update_query_dict({"connect_timeout": "15"})
    if url.host and url.host.endswith(".supabase.com"):
        sslmode = url.query.get("sslmode", "require")
        if sslmode not in ("require", "verify-ca", "verify-full"):
            raise SystemExit("Koneksi Supabase memerlukan TLS (sslmode=require, verify-ca, atau verify-full).")
        url = url.update_query_dict({"sslmode": sslmode})
    return url.render_as_string(hide_password=False), spec["postgres_schema"]


def register_dataset(spec):
    from superset.connectors.sqla.models import SqlaTable, SqlMetric
    from superset.models.core import Database

    uri, schema = warehouse_connection(spec)
    relation = f"{schema}.{VIEW}" if schema else VIEW
    database = db.session.query(Database).filter_by(database_name=spec["database_name"]).one_or_none()
    if database is None:
        database = Database(database_name=spec["database_name"], expose_in_sqllab=False)
        db.session.add(database)
    database.expose_in_sqllab = False
    database.allow_dml = False
    database.set_sqlalchemy_uri(uri)
    db.session.flush()

    dataset = db.session.query(SqlaTable).filter_by(table_name=spec["dataset_name"]).one_or_none()
    if dataset is None:
        dataset = SqlaTable(table_name=spec["dataset_name"], database=database, main_dttm_col="crash_date")
        db.session.add(dataset)
    dataset.database = database
    dataset.schema = schema
    dataset.sql = f"SELECT * FROM {relation}"
    try:
        with database.get_sqla_engine() as engine, engine.connect() as connection:
            connection.execute(text(f"SELECT 1 FROM {relation} LIMIT 1")).close()
        dataset.fetch_metadata()
    except SQLAlchemyError as error:
        raise SystemExit(f"Gagal membaca {relation}: {error.__class__.__name__}") from None
    columns = {column.column_name: column for column in dataset.columns}
    if schema is None or not columns["crash_date"].is_temporal:
        columns["crash_date"].type = "DATE"
        columns["crash_year"].type = "INTEGER"
        columns["severity"].type = "INTEGER"
        columns["state_code"].type = "TEXT"
    if not columns["crash_date"].is_temporal:
        raise SystemExit(f"Kolom crash_date pada {relation} memerlukan tipe DATE atau TIMESTAMP.")
    columns["crash_date"].is_dttm = True
    metrics = {metric.metric_name: metric for metric in dataset.metrics}
    for name, (expression, format_code) in METRICS.items():
        metric = metrics.get(name)
        if metric is None:
            metric = SqlMetric(metric_name=name, table=dataset)
        metric.expression = expression
        metric.d3format = format_code
    db.session.flush()
    return dataset


def register_chart(dataset, title, viz_type, settings):
    from superset.models.slice import Slice

    chart = db.session.query(Slice).filter_by(datasource_id=dataset.id, slice_name=title).one_or_none()
    if chart is None:
        chart = Slice(slice_name=title, datasource_id=dataset.id, datasource_type="table")
        db.session.add(chart)
    chart.viz_type = viz_type
    chart.datasource_name = dataset.table_name
    db.session.flush()
    chart.params = json.dumps({
        "datasource": f"{dataset.id}__table", "slice_id": chart.id, "viz_type": viz_type,
        "adhoc_filters": [], "time_range": "No filter", "row_limit": 1000,
        "color_scheme": "supersetColors", "dashboards": [],
        **({"y_axis_format": METRICS[settings["metric"]][1]} if viz_type == "big_number_total" else {}),
        **settings,
    })
    return chart


def register_dashboard(spec, dataset):
    from superset.models.dashboard import Dashboard

    dashboard = db.session.query(Dashboard).filter_by(slug=spec["slug"]).one_or_none()
    if dashboard is None:
        dashboard = Dashboard(slug=spec["slug"], dashboard_title=spec["name"], published=True)
        db.session.add(dashboard)
    dashboard.dashboard_title = spec["name"]
    dashboard.published = True
    row_ids = [f"ROW-{i}" for i in range(len(CHART_ROWS))]
    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": row_ids, "parents": ["ROOT_ID"]},
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": spec["name"]}},
    }
    charts = []
    for row_id, row in zip(row_ids, CHART_ROWS):
        parents = ["ROOT_ID", "GRID_ID"]
        child_ids = []
        for title, viz_type, width, height, settings in row:
            chart = register_chart(dataset, title, viz_type, settings)
            charts.append(chart)
            chart_id = f"CHART-{chart.id}"
            child_ids.append(chart_id)
            layout[chart_id] = {
                "id": chart_id, "type": "CHART", "children": [], "parents": [*parents, row_id],
                "meta": {"chartId": chart.id, "width": width, "height": height,
                         "sliceName": title, "uuid": str(chart.uuid)},
            }
        layout[row_id] = {
            "id": row_id, "type": "ROW", "children": child_ids, "parents": parents,
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
    dashboard.slices = charts
    dashboard.description = spec["description"]
    dashboard.position_json = json.dumps(layout)
    dashboard.json_metadata = json.dumps({
        "native_filter_configuration": [
            {"id": f"NATIVE_FILTER-{column}", "type": "NATIVE_FILTER", "name": label,
             "filterType": "filter_select", "targets": [{"datasetId": dataset.id, "column": {"name": column}}],
             "controlValues": {"multiSelect": True, "enableEmptyFilter": False},
             "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
             "cascadeParentIds": [], "scope": {"rootPath": ["ROOT_ID"], "excluded": []}}
            for column, label in FILTERS.items()
        ],
        "refresh_frequency": 0,
        "color_scheme": "supersetColors",
    })
    return dashboard, charts


def cleanup_legacy_dashboard():
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.dashboard import Dashboard

    legacy = db.session.query(Dashboard).filter_by(slug=LEGACY_SLUG).one_or_none()
    if legacy is not None:
        orphan_candidates = list(legacy.slices)
        legacy.slices = []
        db.session.delete(legacy)
        db.session.flush()
        for chart in orphan_candidates:
            if not chart.dashboards:
                db.session.delete(chart)
        db.session.flush()
    legacy_table = db.session.query(SqlaTable).filter_by(table_name=VIEW).one_or_none()
    if legacy_table is not None:
        db.session.delete(legacy_table)
        db.session.flush()


def main():
    cleanup_legacy_dashboard()
    for spec in PIPELINES:
        dataset = register_dataset(spec)
        dashboard, charts = register_dashboard(spec, dataset)
        print(f"Dashboard {spec['key'].upper()} siap di /superset/dashboard/{dashboard.slug}/ ({len(charts)} visual, {len(FILTERS)} filter)")
    db.session.commit()


if __name__ == "__main__":
    with create_app().test_request_context():
        main()
