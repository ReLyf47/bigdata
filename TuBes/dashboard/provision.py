"""Provision the TuBes dashboard in an initialized local Apache Superset instance."""

import json
import os
import sqlite3
from pathlib import Path

from superset.app import create_app
from superset.extensions import db


NAME = "Kecelakaan Lalu Lintas AS"
SLUG = "tubes-mobilitas"
VIEW = "dashboard_accidents"
WAREHOUSE_NAME = "TuBes · Warehouse ELT"
DEFAULT_WAREHOUSE = Path(__file__).resolve().parents[1] / "runtime" / "elt.sqlite"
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


def register_dataset():
    from superset.connectors.sqla.models import SqlaTable, SqlMetric
    from superset.models.core import Database

    warehouse = Path(os.environ.get("TUBES_WAREHOUSE", DEFAULT_WAREHOUSE)).resolve(strict=True)
    uri = f"{warehouse.as_uri()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        connection.execute(f"SELECT * FROM {VIEW} LIMIT 1").fetchone()

    database = db.session.query(Database).filter_by(database_name=WAREHOUSE_NAME).one_or_none()
    if database is None:
        database = Database(database_name=WAREHOUSE_NAME, expose_in_sqllab=False)
        db.session.add(database)
    database.set_sqlalchemy_uri(f"sqlite:///{uri}&uri=true")
    db.session.flush()

    dataset = db.session.query(SqlaTable).filter_by(database_id=database.id, table_name=VIEW).one_or_none()
    if dataset is None:
        dataset = SqlaTable(table_name=VIEW, database=database, main_dttm_col="crash_date")
        db.session.add(dataset)
    dataset.fetch_metadata()
    columns = {column.column_name: column for column in dataset.columns}
    columns["crash_date"].type = "DATE"
    columns["crash_date"].is_dttm = True
    columns["crash_year"].type = "INTEGER"
    columns["severity"].type = "INTEGER"
    columns["state_code"].type = "TEXT"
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


def register_dashboard(dataset):
    from superset.models.dashboard import Dashboard

    dashboard = db.session.query(Dashboard).filter_by(slug=SLUG).one_or_none()
    if dashboard is None:
        dashboard = Dashboard(slug=SLUG, dashboard_title=NAME, published=True)
        db.session.add(dashboard)
    row_ids = [f"ROW-{i}" for i in range(len(CHART_ROWS))]
    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": row_ids, "parents": ["ROOT_ID"]},
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": NAME}},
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
    dashboard.description = (
        "Eksplorasi sampel US Accidents (2020–2023). Tingkat dampak 1–4 mengikuti kategori "
        "gangguan lalu lintas dari sumber data."
    )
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
    db.session.commit()
    print(f"Dashboard siap di /superset/dashboard/{SLUG}/ ({len(charts)} visual, {len(FILTERS)} filter)")


if __name__ == "__main__":
    with create_app().test_request_context():
        register_dashboard(register_dataset())
