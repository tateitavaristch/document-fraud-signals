"""CLI: analisa registro estruturado (JSON) ou metadados de um arquivo."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .engine import analyze
from .filemeta import analyze_file
from .report import to_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="document-fraud-signals",
        description="Sinais defensivos e explicáveis de inconsistência em "
                    "documentos de identidade (campos estruturados e "
                    "metadados). Score de revisão humana, nunca veredito. "
                    "Use apenas dados sintéticos ou que você tenha "
                    "autorização para tratar.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser(
        "analyze", help="analisa um registro estruturado em JSON "
                        "(ver examples/)")
    p_analyze.add_argument("input", help="arquivo JSON do registro")
    _common(p_analyze)

    p_file = sub.add_parser(
        "inspect-file", help="inspeciona só os metadados de um arquivo "
                             "JPEG/PNG/PDF (sem decodificar imagem)")
    p_file.add_argument("input", help="arquivo .jpg/.png/.pdf")
    _common(p_file)
    return parser


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--reference-date",
                        help="data de referência YYYY-MM-DD "
                             "(padrão: hoje)")
    parser.add_argument("--format", choices=("markdown", "json"),
                        default="markdown")
    parser.add_argument("--output", help="grava o relatório neste arquivo "
                                         "em vez de imprimir")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    reference = None
    if args.reference_date:
        try:
            reference = date.fromisoformat(args.reference_date)
        except ValueError:
            print(f"data de referência inválida: {args.reference_date}",
                  file=sys.stderr)
            return 2
    try:
        if args.command == "analyze":
            record = json.loads(Path(args.input).read_text(encoding="utf-8"))
            result = analyze(record, reference)
        else:
            result = analyze_file(args.input, reference)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"erro ao ler entrada: {exc}", file=sys.stderr)
        return 2
    output = (json.dumps(result, ensure_ascii=False, indent=2) + "\n"
              if args.format == "json" else to_markdown(result))
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
