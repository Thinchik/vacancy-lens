from __future__ import annotations

import csv
import sqlite3
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS vacancies (
    source_id TEXT PRIMARY KEY,
    published_on TEXT NOT NULL,
    role TEXT NOT NULL,
    city TEXT NOT NULL,
    salary_min INTEGER,
    skills TEXT NOT NULL
);
"""
REQUIRED = {"source_id", "published_on", "role", "city", "salary_min", "skills"}


@dataclass(frozen=True)
class ImportResult:
    imported: int
    rejected: int


def _validate(row: dict[str, str]) -> tuple[str, str, str, str, int | None, str]:
    source_id = row["source_id"].strip()
    role = row["role"].strip()
    city = row["city"].strip()
    try:
        published_on = date.fromisoformat(row["published_on"].strip()).isoformat()
    except ValueError as error:
        raise ValueError("published_on: ожидается дата ГГГГ-ММ-ДД") from error
    if not source_id or not role or not city:
        raise ValueError("source_id, role и city не должны быть пустыми")
    raw_salary = row["salary_min"].strip()
    try:
        salary = int(raw_salary) if raw_salary else None
    except ValueError as error:
        raise ValueError("salary_min должен быть целым числом") from error
    if salary is not None and salary < 0:
        raise ValueError("salary_min не может быть отрицательным")
    skills = ",".join(sorted({s.strip().lower() for s in row["skills"].split("|") if s.strip()}))
    return source_id, published_on, role, city, salary, skills


def import_csv(csv_path: Path, db_path: Path, rejected_path: Path | None = None) -> ImportResult:
    with csv_path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not REQUIRED.issubset(reader.fieldnames):
            raise ValueError(f"В CSV нужны столбцы: {', '.join(sorted(REQUIRED))}")
        valid = []
        rejected = []
        for line_number, row in enumerate(reader, start=2):
            try:
                valid.append(_validate(row))
            except (ValueError, KeyError, TypeError) as error:
                rejected.append({"line": line_number, "source_id": row.get("source_id", ""), "reason": str(error)})
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(SCHEMA)
        connection.executemany(
            """INSERT INTO vacancies VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET
              published_on=excluded.published_on, role=excluded.role,
              city=excluded.city, salary_min=excluded.salary_min, skills=excluded.skills""",
            valid,
        )
    if rejected_path is not None:
        rejected_path.parent.mkdir(parents=True, exist_ok=True)
        with rejected_path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=["line", "source_id", "reason"])
            writer.writeheader()
            writer.writerows(rejected)
    return ImportResult(imported=len(valid), rejected=len(rejected))


def report(db_path: Path, limit: int = 10) -> str:
    if limit < 1:
        raise ValueError("limit должен быть положительным числом")
    if not db_path.is_file():
        raise ValueError(f"Файл базы данных не найден: {db_path}")
    with sqlite3.connect(db_path) as connection:
        rows = connection.execute("SELECT published_on, role, city, salary_min, skills FROM vacancies").fetchall()
    skills = Counter(skill for row in rows for skill in row[4].split(",") if skill)
    cities = Counter(row[2] for row in rows)
    salaries = sorted(row[3] for row in rows if row[3] is not None)
    median = None if not salaries else salaries[(len(salaries) - 1) // 2] if len(salaries) % 2 else (salaries[len(salaries)//2 - 1] + salaries[len(salaries)//2]) / 2
    lines = ["# Отчёт Vacancy Lens", "", f"Вакансий: {len(rows)}", f"Медиана нижней границы зарплаты (валюта источника): {median if median is not None else 'нет данных'}", "", "## Популярные навыки", ""]
    lines += [f"- {name}: {count}" for name, count in skills.most_common(limit)] or ["- Нет навыков"]
    lines += ["", "## Города", ""]
    lines += [f"- {name}: {count}" for name, count in cities.most_common(limit)] or ["- Нет городов"]
    return "\n".join(lines) + "\n"
