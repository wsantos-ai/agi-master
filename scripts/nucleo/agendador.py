"""Agendador de flashcards: escada fixa de intervalos (política escada-v1).

Regras (config/politicas.json, seção flashcards):
- errei:   volta ao estágio 1 e vence no dia seguinte.
- difícil: mantém o estágio; metade do intervalo do estágio, arredondada para cima, mínimo 1 dia.
- bom:     avança 1 estágio (1ª avaliação: estágio 1, 1º intervalo).
- fácil:   avança 2 estágios (1ª avaliação: estágio 2, 2º intervalo).
- No último estágio mantém o intervalo máximo.
- A próxima data conta a partir da revisão efetiva (atrasos não dão bônus).

Estágios são numerados a partir de 1; o estágio n usa escada[n-1] dias.
É uma política operacional inicial, não uma fórmula cientificamente ótima.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

AVALIACOES = ("errei", "dificil", "bom", "facil")


@dataclass(frozen=True)
class Resultado:
    estagio: int
    intervalo_dias: int
    vence_em: date


def proxima_revisao(estagio_atual: int | None, avaliacao: str, escada: list[int],
                    data_revisao: date) -> Resultado:
    if avaliacao not in AVALIACOES:
        raise ValueError(f"avaliação inválida: {avaliacao!r} (use {', '.join(AVALIACOES)})")
    if not escada or any((not isinstance(d, int)) or d < 1 for d in escada):
        raise ValueError("escada deve ser uma lista de inteiros >= 1")
    ultimo = len(escada)
    if estagio_atual is not None and not 1 <= estagio_atual <= ultimo:
        raise ValueError(f"estágio fora da escada: {estagio_atual}")

    if avaliacao == "errei":
        estagio, intervalo = 1, 1
    elif avaliacao == "dificil":
        estagio = estagio_atual or 1
        intervalo = max(1, math.ceil(escada[estagio - 1] / 2))
    else:
        passo = 1 if avaliacao == "bom" else 2
        estagio = passo if estagio_atual is None else estagio_atual + passo
        estagio = min(estagio, ultimo)
        intervalo = escada[estagio - 1]
    return Resultado(estagio, intervalo, data_revisao + timedelta(days=intervalo))
