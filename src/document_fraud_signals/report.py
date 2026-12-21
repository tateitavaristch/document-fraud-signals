"""Relatório Markdown (português) de um resultado de análise."""
from __future__ import annotations


def to_markdown(result: dict) -> str:
    lines = [
        "# Sinais de inconsistência documental — relatório de revisão",
        "",
        f"- **Score de revisão:** {result['score_revisao']}/100 "
        f"(faixa: {result['faixa']})",
        f"- **Recomendação:** {result['recomendacao']}",
        f"- **Data de referência:** {result['reference_date']}",
    ]
    if result.get("arquivo"):
        lines.append(f"- **Arquivo inspecionado (só metadados):** "
                     f"`{result['arquivo']}`")
    lines += ["", f"> {result['aviso']}", ""]
    if not result["sinais"]:
        lines.append("Nenhum sinal disparou nas verificações executadas. "
                     "Isso **não** prova autenticidade.")
    for signal in result["sinais"]:
        lines += [
            f"## {signal['titulo']} (+{signal['peso']}, "
            f"severidade {signal['severidade']})",
            "",
            f"- **Evidência:** {signal['evidencia']}",
            f"- **Por que importa:** {signal['explicacao']}",
            "- **Explicações legítimas possíveis:** "
            + "; ".join(signal["explicacoes_legitimas_possiveis"]),
            f"- **Fonte/base:** {signal['fonte']}",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"
