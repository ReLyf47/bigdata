#!/usr/bin/env python3
"""
build_minggu11_pbip.py - Build the Power BI Project (PBIP) for Week 11 ELT.

Generates `tugas/minggu11/Tugas_Minggu11_Kelompok8/PowerBI/` mirroring the
Week 10 PBIP structure (`BigData.pbip`, `BigData.Report`, `BigData.SemanticModel`),
connected exclusively to the dbt-validated Supabase `analytics` schema tables:
  - `analytics.accidents` (266,656 rows x 27 columns)
  - `analytics.nhtsa_api_cases` (8,779 rows x 12 columns)
"""

import json
import shutil
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MINGGU10_PBI_DIR = PROJECT_ROOT / "tugas" / "minggu10" / "Tugas_Minggu10_Kelompok8" / "PowerBI"
MINGGU11_PBI_DIR = PROJECT_ROOT / "tugas" / "minggu11" / "Tugas_Minggu11_Kelompok8" / "PowerBI"

REPORT_DIR = MINGGU11_PBI_DIR / "BigData.Report"
MODEL_DIR = MINGGU11_PBI_DIR / "BigData.SemanticModel"

UUID_NS = uuid.UUID("9f31c6a0-2a48-4e92-8c7b-5b9a6f4c1100")

SCHEMA_PBIP = "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json"
SCHEMA_PLATFORM = "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json"
SCHEMA_PBIR = "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json"
SCHEMA_PBISM = "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json"
SCHEMA_EDITOR = "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/editorSettings/1.0.0/schema.json"
SCHEMA_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"
SCHEMA_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json"

SUPABASE_HOST = "aws-1-ap-southeast-2.pooler.supabase.com"
SUPABASE_DB = "postgres"

ENTITY_ACCIDENTS = "analytics accidents"
ENTITY_API_CASES = "analytics nhtsa_api_cases"

PAGE1_ID = "b1000000000000000001"
PAGE2_ID = "b2000000000000000001"


def det_uuid(key: str) -> str:
    """Return a deterministic UUID string for stable PBIP/TMDL regeneration."""
    return str(uuid.uuid5(UUID_NS, key))


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def title_container(title_text: str) -> dict:
    escaped = title_text.replace("'", "''")
    return {
        "title": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{escaped}'"}}},
                }
            }
        ]
    }


def column_expr(entity: str, prop: str) -> dict:
    return {
        "Column": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }
    }


def measure_expr(entity: str, prop: str) -> dict:
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }
    }


def aggregation_expr(entity: str, prop: str, func: int = 0) -> dict:
    return {
        "Aggregation": {
            "Expression": column_expr(entity, prop),
            "Function": func,
        }
    }


def date_hierarchy_projection(entity: str, col: str, level: str, active: bool | None = None) -> dict:
    proj = {
        "field": {
            "HierarchyLevel": {
                "Expression": {
                    "Hierarchy": {
                        "Expression": {
                            "PropertyVariationSource": {
                                "Expression": {"SourceRef": {"Entity": entity}},
                                "Name": "Variation",
                                "Property": col,
                            }
                        },
                        "Hierarchy": "Date Hierarchy",
                    }
                },
                "Level": level,
            }
        },
        "queryRef": f"{entity}.{col}.Variation.Date Hierarchy.{level}",
        "nativeQueryRef": f"{col} {level}",
    }
    if active is not None:
        proj["active"] = active
    return proj


def date_hierarchy_projections(entity: str, col: str, include_active: bool = True) -> list[dict]:
    levels = ["Year", "Quarter", "Month", "Day"]
    return [
        date_hierarchy_projection(
            entity,
            col,
            lvl,
            active=(lvl == "Year") if include_active else None,
        )
        for lvl in levels
    ]


def base_visual(name: str, x: int, y: int, width: int, height: int, tab_order: int, visual_body: dict) -> dict:
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {
            "x": x,
            "y": y,
            "z": tab_order,
            "height": height,
            "width": width,
            "tabOrder": tab_order,
        },
        "visual": visual_body,
    }


def create_card_visual(name: str, x: int, y: int, width: int, height: int, tab_order: int, entity: str, measure_name: str) -> dict:
    return base_visual(
        name, x, y, width, height, tab_order,
        {
            "visualType": "card",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": measure_expr(entity, measure_name),
                                "queryRef": f"{entity}.{measure_name}",
                                "nativeQueryRef": measure_name,
                            }
                        ]
                    }
                }
            },
        },
    )


def create_slicer_visual(
    name: str, x: int, y: int, width: int, height: int, tab_order: int,
    entity: str, column_name: str, title_text: str | None = None
) -> dict:
    visual_body = {
        "visualType": "slicer",
        "query": {
            "queryState": {
                "Values": {
                    "projections": [
                        {
                            "field": column_expr(entity, column_name),
                            "queryRef": f"{entity}.{column_name}",
                            "nativeQueryRef": column_name,
                            "active": True,
                        }
                    ]
                }
            }
        },
    }
    if title_text:
        visual_body["visualContainerObjects"] = title_container(title_text)
    return base_visual(name, x, y, width, height, tab_order, visual_body)


def create_line_chart(
    name: str, x: int, y: int, width: int, height: int, tab_order: int,
    entity: str, date_col: str, series_col: str, measure_name: str, title_text: str
) -> dict:
    return base_visual(
        name, x, y, width, height, tab_order,
        {
            "visualType": "lineChart",
            "query": {
                "queryState": {
                    "Category": {"projections": date_hierarchy_projections(entity, date_col, include_active=True)},
                    "Series": {
                        "projections": [
                            {
                                "field": column_expr(entity, series_col),
                                "queryRef": f"{entity}.{series_col}",
                                "nativeQueryRef": series_col,
                            }
                        ]
                    },
                    "Tooltips": {"projections": []},
                    "Y": {
                        "projections": [
                            {
                                "field": measure_expr(entity, measure_name),
                                "queryRef": f"{entity}.{measure_name}",
                                "nativeQueryRef": measure_name,
                            }
                        ]
                    },
                }
            },
            "visualContainerObjects": title_container(title_text),
            "drillFilterOtherVisuals": True,
        },
    )


def create_donut_chart(
    name: str, x: int, y: int, width: int, height: int, tab_order: int,
    entity: str, category_col: str, measure_name: str, title_text: str
) -> dict:
    return base_visual(
        name, x, y, width, height, tab_order,
        {
            "visualType": "donutChart",
            "query": {
                "queryState": {
                    "Category": {
                        "projections": [
                            {
                                "field": column_expr(entity, category_col),
                                "queryRef": f"{entity}.{category_col}",
                                "nativeQueryRef": category_col,
                                "active": True,
                            }
                        ]
                    },
                    "Y": {
                        "projections": [
                            {
                                "field": measure_expr(entity, measure_name),
                                "queryRef": f"{entity}.{measure_name}",
                                "nativeQueryRef": measure_name,
                            }
                        ]
                    },
                }
            },
            "visualContainerObjects": title_container(title_text),
            "drillFilterOtherVisuals": True,
        },
    )


def create_categorical_chart(
    visual_type: str, name: str, x: int, y: int, width: int, height: int, tab_order: int,
    entity: str, category_col: str, y_measure: str | None, y_agg_col: str | None, title_text: str
) -> dict:
    if y_measure is not None:
        y_field = measure_expr(entity, y_measure)
        y_qref = f"{entity}.{y_measure}"
        y_nref = y_measure
    else:
        assert y_agg_col is not None
        y_field = aggregation_expr(entity, y_agg_col, func=0)
        y_qref = f"Sum({entity}.{y_agg_col})"
        y_nref = f"Sum of {y_agg_col}"

    return base_visual(
        name, x, y, width, height, tab_order,
        {
            "visualType": visual_type,
            "query": {
                "queryState": {
                    "Category": {
                        "projections": [
                            {
                                "field": column_expr(entity, category_col),
                                "queryRef": f"{entity}.{category_col}",
                                "nativeQueryRef": category_col,
                                "active": True,
                            }
                        ]
                    },
                    "Y": {
                        "projections": [
                            {
                                "field": y_field,
                                "queryRef": y_qref,
                                "nativeQueryRef": y_nref,
                            }
                        ]
                    },
                },
                "sortDefinition": {
                    "sort": [{"field": y_field, "direction": "Descending"}],
                    "isDefaultSort": True,
                },
            },
            "visualContainerObjects": title_container(title_text),
            "drillFilterOtherVisuals": True,
        },
    )


def create_table_visual(
    name: str, x: int, y: int, width: int, height: int, tab_order: int,
    entity: str, fields: list[tuple[str, str]], title_text: str
) -> dict:
    """fields entries are (kind, column_name) where kind in {'col', 'date', 'sum'}."""
    projections = []
    for kind, col_name in fields:
        if kind == "col":
            projections.append(
                {
                    "field": column_expr(entity, col_name),
                    "queryRef": f"{entity}.{col_name}",
                    "nativeQueryRef": col_name,
                }
            )
        elif kind == "date":
            projections.extend(date_hierarchy_projections(entity, col_name, include_active=False))
        elif kind == "sum":
            projections.append(
                {
                    "field": aggregation_expr(entity, col_name, func=0),
                    "queryRef": f"Sum({entity}.{col_name})",
                    "nativeQueryRef": f"Sum of {col_name}",
                }
            )
        else:
            raise ValueError(f"Unsupported table field kind: {kind}")

    return base_visual(
        name, x, y, width, height, tab_order,
        {
            "visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projections}}},
            "visualContainerObjects": title_container(title_text),
            "drillFilterOtherVisuals": True,
        },
    )


def render_date_template_tmdl(table_name: str, min_max_expr: str | None) -> str:
    is_template = min_max_expr is None
    lines = [
        f"table {table_name}",
        "\tisHidden",
    ]
    if is_template:
        lines.append("\tisPrivate")
    else:
        lines.append("\tshowAsVariationsOnly")
    lines.extend([
        f"\tlineageTag: {det_uuid(table_name + ':table')}",
        "",
        "\tcolumn Date",
        "\t\tdataType: dateTime",
        "\t\tisHidden",
        "\t\tformatString: General Date",
        f"\t\tlineageTag: {det_uuid(table_name + ':Date')}",
        "\t\tdataCategory: PaddedDateTableDates",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [Date]",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\tcolumn Year = YEAR([Date])",
        "\t\tdataType: int64",
        "\t\tisHidden",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {det_uuid(table_name + ':Year')}",
        "\t\tdataCategory: Years",
        "\t\tsummarizeBy: none",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\t\tannotation TemplateId = Year",
        "",
        "\tcolumn MonthNo = MONTH([Date])",
        "\t\tdataType: int64",
        "\t\tisHidden",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {det_uuid(table_name + ':MonthNo')}",
        "\t\tdataCategory: MonthOfYear",
        "\t\tsummarizeBy: none",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\t\tannotation TemplateId = MonthNumber",
        "",
        '\tcolumn Month = FORMAT([Date], "MMMM")',
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {det_uuid(table_name + ':Month')}",
        "\t\tdataCategory: Months",
        "\t\tsummarizeBy: none",
        "\t\tsortByColumn: MonthNo",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\t\tannotation TemplateId = Month",
        "",
        "\tcolumn QuarterNo = INT(([MonthNo] + 2) / 3)",
        "\t\tdataType: int64",
        "\t\tisHidden",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {det_uuid(table_name + ':QuarterNo')}",
        "\t\tdataCategory: QuarterOfYear",
        "\t\tsummarizeBy: none",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\t\tannotation TemplateId = QuarterNumber",
        "",
        '\tcolumn Quarter = "Qtr " & [QuarterNo]',
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {det_uuid(table_name + ':Quarter')}",
        "\t\tdataCategory: Quarters",
        "\t\tsummarizeBy: none",
        "\t\tsortByColumn: QuarterNo",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\t\tannotation TemplateId = Quarter",
        "",
        "\tcolumn Day = DAY([Date])",
        "\t\tdataType: int64",
        "\t\tisHidden",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {det_uuid(table_name + ':Day')}",
        "\t\tdataCategory: DayOfMonth",
        "\t\tsummarizeBy: none",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\t\tannotation TemplateId = Day",
        "",
        "\thierarchy 'Date Hierarchy'",
        f"\t\tlineageTag: {det_uuid(table_name + ':Hierarchy')}",
        "",
        "\t\tlevel Year",
        f"\t\t\tlineageTag: {det_uuid(table_name + ':LevelYear')}",
        "\t\t\tcolumn: Year",
        "",
        "\t\tlevel Quarter",
        f"\t\t\tlineageTag: {det_uuid(table_name + ':LevelQuarter')}",
        "\t\t\tcolumn: Quarter",
        "",
        "\t\tlevel Month",
        f"\t\t\tlineageTag: {det_uuid(table_name + ':LevelMonth')}",
        "\t\t\tcolumn: Month",
        "",
        "\t\tlevel Day",
        f"\t\t\tlineageTag: {det_uuid(table_name + ':LevelDay')}",
        "\t\t\tcolumn: Day",
        "",
        "\t\tannotation TemplateId = DateHierarchy",
        "",
        f"\tpartition {table_name} = calculated",
        "\t\tmode: import",
    ])
    if is_template:
        lines.extend([
            "\t\tsource = Calendar(Date(2015,1,1), Date(2015,1,1))",
            "",
            "\tannotation __PBI_TemplateDateTable = true",
            "",
            "\tannotation DefaultItem = DateHierarchy",
        ])
    else:
        lines.extend([
            f"\t\tsource = {min_max_expr}",
            "",
            "\tannotation __PBI_LocalDateTable = true",
        ])
    return "\n".join(lines) + "\n"


def render_column_tmdl(
    table_key: str,
    col_name: str,
    data_type: str,
    summarize_by: str,
    format_string: str | None = None,
    variation: tuple[str, str] | None = None,
    underlying_date_only: bool = False,
    quote_col: bool = False,
) -> list[str]:
    col_decl = f"'{col_name}'" if quote_col else col_name
    lines = [
        f"\tcolumn {col_decl}",
        f"\t\tdataType: {data_type}",
    ]
    if format_string:
        lines.append(f"\t\tformatString: {format_string}")
    lines.extend([
        f"\t\tlineageTag: {det_uuid(f'{table_key}:col:{col_name}')}",
        f"\t\tsummarizeBy: {summarize_by}",
        f"\t\tsourceColumn: {col_name}",
    ])
    if variation is not None:
        rel_uuid, local_date_tbl = variation
        lines.extend([
            "",
            "\t\tvariation Variation",
            "\t\t\tisDefault",
            f"\t\t\trelationship: {rel_uuid}",
            f"\t\t\tdefaultHierarchy: {local_date_tbl}.'Date Hierarchy'",
        ])
    lines.extend([
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
    ])
    if underlying_date_only:
        lines.extend([
            "",
            "\t\tannotation UnderlyingDateTimeDataType = Date",
        ])
    lines.append("")
    return lines


def render_measure_tmdl(table_key: str, name: str, expr: str, fmt: str) -> list[str]:
    return [
        f"\tmeasure '{name}' = {expr}",
        f"\t\tformatString: {fmt}",
        f"\t\tlineageTag: {det_uuid(f'{table_key}:measure:{name}')}",
        "",
    ]


def build_semantic_model() -> dict[str, tuple[str, str]]:
    """Build BigData.SemanticModel and return LocalDateTable references."""
    template_tbl = f"DateTableTemplate_{det_uuid('template')}"
    local_dates = {
        "Accident_Date": (
            f"LocalDateTable_{det_uuid('ldt:accidents:Accident_Date')}",
            det_uuid("rel:accidents:Accident_Date"),
            f"Calendar(Date(Year(MIN('{ENTITY_ACCIDENTS}'[Accident_Date])), 1, 1), Date(Year(MAX('{ENTITY_ACCIDENTS}'[Accident_Date])), 12, 31))",
        ),
        "Start_Time": (
            f"LocalDateTable_{det_uuid('ldt:accidents:Start_Time')}",
            det_uuid("rel:accidents:Start_Time"),
            f"Calendar(Date(Year(MIN('{ENTITY_ACCIDENTS}'[Start_Time])), 1, 1), Date(Year(MAX('{ENTITY_ACCIDENTS}'[Start_Time])), 12, 31))",
        ),
        "End_Time": (
            f"LocalDateTable_{det_uuid('ldt:accidents:End_Time')}",
            det_uuid("rel:accidents:End_Time"),
            f"Calendar(Date(Year(MIN('{ENTITY_ACCIDENTS}'[End_Time])), 1, 1), Date(Year(MAX('{ENTITY_ACCIDENTS}'[End_Time])), 12, 31))",
        ),
        "Crash_Date": (
            f"LocalDateTable_{det_uuid('ldt:api:Crash_Date')}",
            det_uuid("rel:api:Crash_Date"),
            f"Calendar(Date(Year(MIN('{ENTITY_API_CASES}'[Crash_Date])), 1, 1), Date(Year(MAX('{ENTITY_API_CASES}'[Crash_Date])), 12, 31))",
        ),
    }

    write_json(
        MODEL_DIR / ".platform",
        {
            "$schema": SCHEMA_PLATFORM,
            "metadata": {"type": "SemanticModel", "displayName": "BigData"},
            "config": {"version": "2.0", "logicalId": det_uuid("platform:SemanticModel")},
        },
    )
    write_json(
        MODEL_DIR / ".pbi" / "editorSettings.json",
        {
            "$schema": SCHEMA_EDITOR,
            "autodetectRelationships": True,
            "parallelQueryLoading": True,
            "typeDetectionEnabled": True,
            "relationshipImportEnabled": True,
            "shouldNotifyUserOfNameConflictResolution": True,
        },
    )
    write_json(
        MODEL_DIR / "definition.pbism",
        {"$schema": SCHEMA_PBISM, "version": "4.2", "settings": {}},
    )

    def_dir = MODEL_DIR / "definition"
    write_text(def_dir / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n")
    write_text(def_dir / "cultures" / "en-US.tmdl", "cultureInfo en-US\n")

    model_lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-ID",
        "\tvalueFilterBehavior: independent",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 1",
        "",
        f'annotation PBI_QueryOrder = ["{ENTITY_ACCIDENTS}","{ENTITY_API_CASES}"]',
        "",
        'annotation PBI_ProTooling = ["DevMode"]',
        "",
        f"ref table '{ENTITY_ACCIDENTS}'",
        f"ref table '{ENTITY_API_CASES}'",
        f"ref table {template_tbl}",
    ]
    for tbl_name, _, _ in local_dates.values():
        model_lines.append(f"ref table {tbl_name}")
    model_lines.extend(["", "ref cultureInfo en-US", ""])
    write_text(def_dir / "model.tmdl", "\n".join(model_lines))

    rel_lines = [
        f"relationship {local_dates['Accident_Date'][1]}",
        "\tjoinOnDateBehavior: datePartOnly",
        f"\tfromColumn: '{ENTITY_ACCIDENTS}'.Accident_Date",
        f"\ttoColumn: {local_dates['Accident_Date'][0]}.Date",
        "",
        f"relationship {local_dates['Start_Time'][1]}",
        "\tjoinOnDateBehavior: datePartOnly",
        f"\tfromColumn: '{ENTITY_ACCIDENTS}'.Start_Time",
        f"\ttoColumn: {local_dates['Start_Time'][0]}.Date",
        "",
        f"relationship {local_dates['End_Time'][1]}",
        "\tjoinOnDateBehavior: datePartOnly",
        f"\tfromColumn: '{ENTITY_ACCIDENTS}'.End_Time",
        f"\ttoColumn: {local_dates['End_Time'][0]}.Date",
        "",
        f"relationship {local_dates['Crash_Date'][1]}",
        "\tjoinOnDateBehavior: datePartOnly",
        f"\tfromColumn: '{ENTITY_API_CASES}'.Crash_Date",
        f"\ttoColumn: {local_dates['Crash_Date'][0]}.Date",
        "",
    ]
    write_text(def_dir / "relationships.tmdl", "\n".join(rel_lines))

    tables_dir = def_dir / "tables"
    write_text(tables_dir / f"{template_tbl}.tmdl", render_date_template_tmdl(template_tbl, None))
    for tbl_name, _, dax_src in local_dates.values():
        write_text(tables_dir / f"{tbl_name}.tmdl", render_date_template_tmdl(tbl_name, dax_src))

    # Table 1: analytics.accidents (27 columns)
    acc_lines = [
        f"table '{ENTITY_ACCIDENTS}'",
        f"\tlineageTag: {det_uuid('table:analytics_accidents')}",
        "",
    ]
    acc_measures = [
        ("Total Accidents", f"DISTINCTCOUNT('{ENTITY_ACCIDENTS}'[ID])", "#,##0"),
        ("Severe Accidents", f"CALCULATE(DISTINCTCOUNT('{ENTITY_ACCIDENTS}'[ID]), '{ENTITY_ACCIDENTS}'[Severity] = 4)", "#,##0"),
        ("Severe Case Rate", "DIVIDE([Severe Accidents], [Total Accidents], 0)", "0.00%;-0.00%;0.00%"),
        ("Avg Duration (Min)", f"AVERAGE('{ENTITY_ACCIDENTS}'[Duration_Minutes])", "0.00"),
        ("Weekend Accidents", f"CALCULATE(DISTINCTCOUNT('{ENTITY_ACCIDENTS}'[ID]), '{ENTITY_ACCIDENTS}'[Is_Weekend] = 1)", "#,##0"),
        ("Avg Temperature (F)", f"AVERAGE('{ENTITY_ACCIDENTS}'[Temperature(F)])", "0.0"),
    ]
    for m_name, m_expr, m_fmt in acc_measures:
        acc_lines.extend(render_measure_tmdl("accidents", m_name, m_expr, m_fmt))

    acc_cols = [
        ("ID", "string", "none", None, None, False, False),
        ("Severity", "int64", "none", "0", None, False, False),
        ("Severity_Label", "string", "none", None, None, False, False),
        ("Start_Time", "dateTime", "none", "General Date", (local_dates["Start_Time"][1], local_dates["Start_Time"][0]), False, False),
        ("End_Time", "dateTime", "none", "General Date", (local_dates["End_Time"][1], local_dates["End_Time"][0]), False, False),
        ("Accident_Date", "dateTime", "none", "Long Date", (local_dates["Accident_Date"][1], local_dates["Accident_Date"][0]), True, False),
        ("Month", "int64", "none", "0", None, False, False),
        ("Hour", "int64", "none", "0", None, False, False),
        ("Day_of_Week", "string", "none", None, None, False, False),
        ("Is_Weekend", "int64", "none", "0", None, False, False),
        ("Duration_Minutes", "double", "sum", "#,##0.00", None, False, False),
        ("Duration_Category", "string", "none", None, None, False, False),
        ("City", "string", "none", None, None, False, False),
        ("County", "string", "none", None, None, False, False),
        ("State", "string", "none", None, None, False, False),
        ("NHTSA_State_ID", "int64", "none", "0", None, False, False),
        ("NHTSA_State_Name", "string", "none", None, None, False, False),
        ("NHTSA_Region", "string", "none", None, None, False, False),
        ("NHTSA_Fatality_Risk_Tier", "string", "none", None, None, False, False),
        ("NHTSA_API_Latest_FARS_Year", "int64", "none", "0", None, False, False),
        ("Temperature(F)", "double", "sum", "0.0", None, False, True),
        ("Humidity(%)", "double", "sum", "0.0", None, False, True),
        ("Visibility(mi)", "double", "sum", "0.0", None, False, True),
        ("Weather_Condition", "string", "none", None, None, False, False),
        ("Weather_Group", "string", "none", None, None, False, False),
        ("Weather_Code", "int64", "none", "0", None, False, False),
        ("Data_Source", "string", "none", None, None, False, False),
    ]
    for col_name, dtype, summ, fmt, var, date_only, quote_col in acc_cols:
        acc_lines.extend(render_column_tmdl("accidents", col_name, dtype, summ, fmt, var, date_only, quote_col))

    acc_lines.extend([
        f"\tpartition '{ENTITY_ACCIDENTS}' = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Source = PostgreSQL.Database("{SUPABASE_HOST}", "{SUPABASE_DB}"),',
        '\t\t\t\t    analytics_accidents = Source{[Schema="analytics",Item="accidents"]}[Data]',
        "\t\t\t\tin",
        "\t\t\t\t    analytics_accidents",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ])
    write_text(tables_dir / f"{ENTITY_ACCIDENTS}.tmdl", "\n".join(acc_lines))

    # Table 2: analytics.nhtsa_api_cases (12 columns)
    api_lines = [
        f"table '{ENTITY_API_CASES}'",
        f"\tlineageTag: {det_uuid('table:analytics_nhtsa_api_cases')}",
        "",
    ]
    api_measures = [
        ("Total Cases", f"COUNTROWS('{ENTITY_API_CASES}')", "#,##0"),
        ("Total Fatalities", f"SUM('{ENTITY_API_CASES}'[Fatals])", "#,##0"),
        ("Total Vehicles", f"SUM('{ENTITY_API_CASES}'[TotalVehicles])", "#,##0"),
        ("Avg Fatalities", f"AVERAGE('{ENTITY_API_CASES}'[Fatals])", "0.00"),
        ("Total Persons", f"SUM('{ENTITY_API_CASES}'[Persons])", "#,##0"),
        ("Total Pedestrians", f"SUM('{ENTITY_API_CASES}'[Peds])", "#,##0"),
    ]
    for m_name, m_expr, m_fmt in api_measures:
        api_lines.extend(render_measure_tmdl("api", m_name, m_expr, m_fmt))

    api_cols = [
        ("St_Case", "int64", "none", "0", None),
        ("State", "string", "none", None, None),
        ("StateName", "string", "none", None, None),
        ("CountyName", "string", "none", None, None),
        ("Crash_Date", "dateTime", "none", "General Date", (local_dates["Crash_Date"][1], local_dates["Crash_Date"][0])),
        ("Fatals", "int64", "sum", "0", None),
        ("Peds", "int64", "sum", "0", None),
        ("Persons", "int64", "sum", "0", None),
        ("TotalVehicles", "int64", "sum", "0", None),
        ("NHTSA_Region", "string", "none", None, None),
        ("Fatality_Risk_Tier", "string", "none", None, None),
        ("Data_Source", "string", "none", None, None),
    ]
    for col_name, dtype, summ, fmt, var in api_cols:
        api_lines.extend(render_column_tmdl("api", col_name, dtype, summ, fmt, var, False, False))

    api_lines.extend([
        f"\tpartition '{ENTITY_API_CASES}' = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Source = PostgreSQL.Database("{SUPABASE_HOST}", "{SUPABASE_DB}"),',
        '\t\t\t\t    analytics_nhtsa_api_cases = Source{[Schema="analytics",Item="nhtsa_api_cases"]}[Data]',
        "\t\t\t\tin",
        "\t\t\t\t    analytics_nhtsa_api_cases",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ])
    write_text(tables_dir / f"{ENTITY_API_CASES}.tmdl", "\n".join(api_lines))

    return {k: (v[0], v[1]) for k, v in local_dates.items()}


def build_report() -> None:
    write_json(
        REPORT_DIR / ".platform",
        {
            "$schema": SCHEMA_PLATFORM,
            "metadata": {"type": "Report", "displayName": "BigData"},
            "config": {"version": "2.0", "logicalId": det_uuid("platform:Report")},
        },
    )
    write_json(
        REPORT_DIR / "definition.pbir",
        {
            "$schema": SCHEMA_PBIR,
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../BigData.SemanticModel"}},
        },
    )

    theme_src = MINGGU10_PBI_DIR / "BigData.Report" / "StaticResources" / "SharedResources" / "BaseThemes" / "Fluent2-CY26SU10.json"
    theme_dst = REPORT_DIR / "StaticResources" / "SharedResources" / "BaseThemes" / "Fluent2-CY26SU10.json"
    theme_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(theme_src, theme_dst)

    def_dir = REPORT_DIR / "definition"
    write_json(def_dir / "version.json", {"$schema": SCHEMA_VERSION, "version": "2.0.0"})
    write_json(
        def_dir / "report.json",
        {
            "$schema": SCHEMA_REPORT,
            "themeCollection": {
                "baseTheme": {
                    "name": "Fluent2-CY26SU10",
                    "reportVersionAtImport": {"visual": "2.14.0", "report": "3.4.0", "page": "2.3.1"},
                    "type": "SharedResources",
                }
            },
            "objects": {
                "section": [{"properties": {"verticalAlignment": {"expr": {"Literal": {"Value": "'Top'"}}}}}],
                "outspacePane": [{"properties": {"expanded": {"expr": {"Literal": {"Value": "false"}}}}}],
            },
            "resourcePackages": [
                {
                    "name": "SharedResources",
                    "type": "SharedResources",
                    "items": [
                        {
                            "name": "Fluent2-CY26SU10",
                            "path": "BaseThemes/Fluent2-CY26SU10.json",
                            "type": "BaseTheme",
                        }
                    ],
                }
            ],
            "settings": {
                "useStylableVisualContainerHeader": True,
                "exportDataMode": "AllowSummarized",
                "defaultDrillFilterOtherVisuals": True,
                "allowChangeFilterTypes": True,
                "useEnhancedTooltips": True,
                "useDefaultAggregateDisplayName": True,
            },
        },
    )

    pages_dir = def_dir / "pages"
    write_json(
        pages_dir / "pages.json",
        {
            "$schema": SCHEMA_PAGES,
            "pageOrder": [PAGE1_ID, PAGE2_ID],
            "activePageName": PAGE1_ID,
        },
    )

    # Page 1: US Accidents Analytics (analytics.accidents)
    p1_dir = pages_dir / PAGE1_ID
    write_json(
        p1_dir / "page.json",
        {
            "$schema": SCHEMA_PAGE,
            "name": PAGE1_ID,
            "displayName": "US Accidents Analytics",
            "displayOption": "FitToPage",
            "height": 1080,
            "width": 1920,
        },
    )

    p1_visuals = [
        create_card_visual("c1000000000000000001", 30, 30, 330, 150, 1, ENTITY_ACCIDENTS, "Total Accidents"),
        create_card_visual("c1000000000000000002", 380, 30, 330, 150, 2, ENTITY_ACCIDENTS, "Severe Accidents"),
        create_card_visual("c1000000000000000003", 730, 30, 330, 150, 3, ENTITY_ACCIDENTS, "Severe Case Rate"),
        create_card_visual("c1000000000000000004", 1080, 30, 330, 150, 4, ENTITY_ACCIDENTS, "Avg Duration (Min)"),
        create_slicer_visual("c1000000000000000005", 1430, 30, 220, 150, 5, ENTITY_ACCIDENTS, "NHTSA_Region", "Filter Wilayah"),
        create_slicer_visual("c1000000000000000006", 1670, 30, 220, 150, 6, ENTITY_ACCIDENTS, "Severity_Label", "Filter Keparahan"),
        create_line_chart(
            "c2000000000000000001", 30, 200, 1180, 470, 7,
            ENTITY_ACCIDENTS, "Accident_Date", "Severity_Label", "Total Accidents",
            "Tren Kecelakaan Tahunan per Tingkat Keparahan (2020-2024)",
        ),
        create_donut_chart(
            "c2000000000000000002", 1230, 200, 660, 470, 8,
            ENTITY_ACCIDENTS, "Weather_Group", "Total Accidents",
            "Distribusi Kecelakaan berdasarkan Kelompok Cuaca",
        ),
        create_categorical_chart(
            "barChart", "c3000000000000000001", 30, 690, 600, 360, 9,
            ENTITY_ACCIDENTS, "NHTSA_State_Name", "Total Accidents", None,
            "Total Kecelakaan per Negara Bagian",
        ),
        create_categorical_chart(
            "columnChart", "c3000000000000000002", 650, 690, 590, 360, 10,
            ENTITY_ACCIDENTS, "NHTSA_Region", "Total Accidents", None,
            "Sebaran Kecelakaan per Wilayah NHTSA",
        ),
        create_table_visual(
            "c3000000000000000003", 1260, 690, 630, 360, 11,
            ENTITY_ACCIDENTS,
            [
                ("col", "ID"),
                ("col", "NHTSA_State_Name"),
                ("col", "County"),
                ("date", "Accident_Date"),
                ("col", "Severity_Label"),
                ("col", "Weather_Group"),
                ("col", "Duration_Category"),
                ("sum", "Duration_Minutes"),
            ],
            "Ringkasan Detail Insiden Kecelakaan",
        ),
    ]
    for vis in p1_visuals:
        write_json(p1_dir / "visuals" / vis["name"] / "visual.json", vis)

    # Page 2: NHTSA Fatal Cases (analytics.nhtsa_api_cases)
    p2_dir = pages_dir / PAGE2_ID
    write_json(
        p2_dir / "page.json",
        {
            "$schema": SCHEMA_PAGE,
            "name": PAGE2_ID,
            "displayName": "NHTSA Fatal Cases",
            "displayOption": "FitToPage",
            "height": 1080,
            "width": 1920,
        },
    )

    p2_visuals = [
        create_card_visual("d1000000000000000001", 30, 30, 330, 150, 1, ENTITY_API_CASES, "Total Cases"),
        create_card_visual("d1000000000000000002", 380, 30, 330, 150, 2, ENTITY_API_CASES, "Total Fatalities"),
        create_card_visual("d1000000000000000003", 730, 30, 330, 150, 3, ENTITY_API_CASES, "Total Vehicles"),
        create_card_visual("d1000000000000000004", 1080, 30, 330, 150, 4, ENTITY_API_CASES, "Avg Fatalities"),
        create_slicer_visual("d1000000000000000005", 1430, 30, 460, 150, 5, ENTITY_API_CASES, "StateName", "Filter Negara Bagian"),
        create_line_chart(
            "d2000000000000000001", 30, 200, 1180, 470, 6,
            ENTITY_API_CASES, "Crash_Date", "StateName", "Total Cases",
            "Tren Kasus Fatal NHTSA CrashAPI (2020-2024)",
        ),
        create_donut_chart(
            "d2000000000000000002", 1230, 200, 660, 470, 7,
            ENTITY_API_CASES, "StateName", "Total Fatalities",
            "Proporsi Korban Jiwa per Negara Bagian",
        ),
        create_categorical_chart(
            "barChart", "d3000000000000000001", 30, 690, 600, 360, 8,
            ENTITY_API_CASES, "StateName", "Total Fatalities", None,
            "Total Korban Jiwa per Negara Bagian",
        ),
        create_categorical_chart(
            "columnChart", "d3000000000000000002", 650, 690, 590, 360, 9,
            ENTITY_API_CASES, "CountyName", None, "Fatals",
            "Top County berdasarkan Jumlah Korban Jiwa",
        ),
        create_table_visual(
            "d3000000000000000003", 1260, 690, 630, 360, 10,
            ENTITY_API_CASES,
            [
                ("col", "St_Case"),
                ("col", "CountyName"),
                ("date", "Crash_Date"),
                ("col", "StateName"),
                ("sum", "Fatals"),
                ("sum", "TotalVehicles"),
                ("sum", "Persons"),
                ("sum", "Peds"),
                ("col", "Fatality_Risk_Tier"),
            ],
            "Detail Kasus Fatal NHTSA CrashAPI",
        ),
    ]
    for vis in p2_visuals:
        write_json(p2_dir / "visuals" / vis["name"] / "visual.json", vis)


def build_all() -> None:
    if MINGGU11_PBI_DIR.exists():
        for child in MINGGU11_PBI_DIR.iterdir():
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
    MINGGU11_PBI_DIR.mkdir(parents=True, exist_ok=True)

    write_json(
        MINGGU11_PBI_DIR / "BigData.pbip",
        {
            "$schema": SCHEMA_PBIP,
            "version": "1.0",
            "artifacts": [{"report": {"path": "BigData.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    build_semantic_model()
    build_report()
    print(f"[+] Built Week 11 Power BI PBIP project at: {MINGGU11_PBI_DIR}")


if __name__ == "__main__":
    build_all()
