// Power Query (M) — Power BI Connection to Supabase `analytics` Schema (Minggu 11 ELT)
// Only reads mature, dbt-validated tables in schema `analytics` (never `raw`).
let
    Source = PostgreSQL.Database("aws-1-ap-southeast-2.pooler.supabase.com:5432", "postgres"),
    AnalyticsAccidents = Source{[Schema="analytics",Item="accidents"]}[Data],
    AnalyticsNhtsaApiCases = Source{[Schema="analytics",Item="nhtsa_api_cases"]}[Data]
in
    AnalyticsAccidents
