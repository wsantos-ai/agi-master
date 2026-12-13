"""Datas e horas no fuso do perfil."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone, tzinfo

FUSO_PADRAO = "America/Sao_Paulo"

_RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fuso(nome: str | None = None) -> tzinfo:
    """Retorna o fuso pedido. Sem base de fusos (Windows sem tzdata), usa UTC-3 fixo,
    que coincide com America/Sao_Paulo desde o fim do horário de verão (2019)."""
    nome = nome or FUSO_PADRAO
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(nome)
    except Exception:  # pragma: no cover - depende da plataforma
        return timezone(timedelta(hours=-3), "UTC-3")


def agora(tz: tzinfo) -> datetime:
    return datetime.now(tz).replace(microsecond=0)


def agora_iso(tz: tzinfo) -> str:
    return agora(tz).isoformat()


def hoje(tz: tzinfo) -> date:
    return agora(tz).date()


def validar_data(texto: str, campo: str) -> date:
    if not isinstance(texto, str) or not _RE_DATA.match(texto):
        raise ValueError(f"{campo}: data inválida {texto!r} (use AAAA-MM-DD)")
    return date.fromisoformat(texto)


def validar_data_ou_datahora(texto: str, campo: str) -> str:
    """Aceita AAAA-MM-DD ou data-hora ISO 8601. Devolve o texto normalizado."""
    if not isinstance(texto, str):
        raise ValueError(f"{campo}: esperado texto com data, recebido {texto!r}")
    if _RE_DATA.match(texto):
        return date.fromisoformat(texto).isoformat()
    try:
        return datetime.fromisoformat(texto).isoformat()
    except ValueError as exc:
        raise ValueError(f"{campo}: data/hora inválida {texto!r}") from exc
