import argparse
from pathlib import Path

from .pipeline import import_csv, report


def main() -> None:
    parser = argparse.ArgumentParser(description="Локальный анализ вакансий из CSV")
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser("import", help="Проверить и загрузить строки CSV")
    load.add_argument("csv", type=Path)
    load.add_argument("--db", type=Path, default=Path("vacancies.sqlite3"))
    load.add_argument("--rejected", type=Path, default=Path("rejected.csv"))
    summary = commands.add_parser("report", help="Создать отчёт Markdown")
    summary.add_argument("--db", type=Path, default=Path("vacancies.sqlite3"))
    summary.add_argument("--output", type=Path, default=Path("report.md"))
    summary.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    try:
        if args.command == "import":
            result = import_csv(args.csv, args.db, args.rejected)
            print(f"Загружено: {result.imported}; отклонено: {result.rejected}")
        else:
            args.output.write_text(report(args.db, args.limit), encoding="utf-8")
            print(f"Отчёт сохранён: {args.output}")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
