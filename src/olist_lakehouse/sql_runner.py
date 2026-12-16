"""Run layered .sql files through Spark SQL, in filename order."""
from __future__ import annotations

import re
import time
from pathlib import Path

from pyspark.sql import SparkSession

from .config import ANALYSIS_END, ANALYSIS_START, SQL_DIR

PARAMS = {"start": ANALYSIS_START, "end": ANALYSIS_END}


def split_statements(sql: str) -> list[str]:
    """Strip `--` comments and split on semicolons. SQL files here never put a
    semicolon inside a string literal, which keeps this deliberately simple."""
    no_comments = re.sub(r"--[^\n]*", "", sql)
    return [s.strip() for s in no_comments.split(";") if s.strip()]


def render(sql: str, params: dict[str, str] | None = None) -> str:
    for key, value in (params or PARAMS).items():
        sql = sql.replace("${" + key + "}", value)
    return sql


def run_layer(spark: SparkSession, layer: str) -> dict[str, float]:
    spark.sql(f"CREATE DATABASE IF NOT EXISTS {layer}")
    timings: dict[str, float] = {}
    for path in sorted(Path(SQL_DIR, layer).glob("*.sql")):
        t0 = time.perf_counter()
        for stmt in split_statements(render(path.read_text())):
            spark.sql(stmt)
        timings[path.name] = round(time.perf_counter() - t0, 2)
    return timings
