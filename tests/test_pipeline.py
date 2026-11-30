import sqlite3

import pytest

from vacancy_lens.pipeline import import_csv, report


def test_import_is_idempotent_and_rejects_bad_rows(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text(
        "source_id,published_on,role,city,salary_min,skills\n"
        "a,2026-11-01,Python Developer,Moscow,100000,Python|SQL|python\n"
        "b,not-a-date,Analyst,Moscow,90000,SQL\n",
        encoding="utf-8",
    )
    db = tmp_path / "data.db"
    rejected = tmp_path / "rejected.csv"
    assert import_csv(source, db, rejected).imported == 1
    assert import_csv(source, db, rejected).rejected == 1
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT COUNT(*) FROM vacancies").fetchone()[0] == 1
    assert "Python" not in report(db)
    assert "python: 1" in report(db)
    assert "b" in rejected.read_text(encoding="utf-8")
    assert "ожидается дата" in rejected.read_text(encoding="utf-8")


def test_missing_columns_fail_before_database_is_created(tmp_path):
    source = tmp_path / "bad.csv"
    source.write_text("source_id,role\na,Developer\n", encoding="utf-8")
    db = tmp_path / "data.db"
    with pytest.raises(ValueError, match="В CSV нужны столбцы"):
        import_csv(source, db)
    assert not db.exists()
