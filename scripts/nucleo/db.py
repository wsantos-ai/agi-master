"""Conexão, migrações e backup do banco SQLite."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BANCO_PADRAO = RAIZ / "dados" / "estudos.sqlite"
MIGRACOES_PADRAO = RAIZ / "dados" / "migracoes"
BACKUPS_PADRAO = RAIZ / "dados" / "backups"
CONFIG_PADRAO = RAIZ / "config"

_RE_MIGRACAO = re.compile(r"^(\d{4})_([\w-]+)\.sql$")


@dataclass(frozen=True)
class Migracao:
    versao: int
    nome: str
    caminho: Path

    @property
    def sha256(self) -> str:
        return sha256_arquivo(self.caminho)


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 16), b""):
            h.update(bloco)
    return h.hexdigest()


def sha256_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def conectar(caminho: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(str(caminho), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transacao(conn: sqlite3.Connection):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def listar_migracoes(pasta: Path) -> list[Migracao]:
    itens = []
    for arq in sorted(pasta.glob("*.sql")):
        m = _RE_MIGRACAO.match(arq.name)
        if not m:
            raise ValueError(f"nome de migração inválido: {arq.name} (use NNNN_nome.sql)")
        itens.append(Migracao(int(m.group(1)), m.group(2), arq))
    versoes = [m.versao for m in itens]
    if len(set(versoes)) != len(versoes):
        raise ValueError("há migrações com o mesmo número")
    return itens


def _garantir_tabela_migracoes(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS schema_migracoes (
               versao     INTEGER PRIMARY KEY,
               nome       TEXT NOT NULL,
               sha256     TEXT NOT NULL,
               aplicada_em TEXT NOT NULL)"""
    )


def migracoes_aplicadas(conn: sqlite3.Connection) -> dict[int, sqlite3.Row]:
    _garantir_tabela_migracoes(conn)
    return {r["versao"]: r for r in conn.execute("SELECT * FROM schema_migracoes")}


def migracoes_pendentes(conn: sqlite3.Connection, pasta: Path) -> list[Migracao]:
    aplicadas = migracoes_aplicadas(conn)
    pendentes = []
    for m in listar_migracoes(pasta):
        if m.versao in aplicadas:
            if aplicadas[m.versao]["sha256"] != m.sha256:
                raise RuntimeError(
                    f"a migração {m.caminho.name} foi alterada depois de aplicada; "
                    "crie uma nova migração em vez de editar a antiga")
        else:
            pendentes.append(m)
    return pendentes


def banco_tem_dados(conn: sqlite3.Connection) -> bool:
    tabelas = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
        "AND name <> 'schema_migracoes'")]
    for t in tabelas:
        if conn.execute(f'SELECT 1 FROM "{t}" LIMIT 1').fetchone():
            return True
    return False


def migrar(conn: sqlite3.Connection, pasta: Path, agora_iso: str) -> list[Migracao]:
    """Aplica migrações pendentes, cada uma em sua própria transação."""
    aplicadas = []
    for m in migracoes_pendentes(conn, pasta):
        sql = m.caminho.read_text(encoding="utf-8")
        registro = ("INSERT INTO schema_migracoes (versao, nome, sha256, aplicada_em) "
                    f"VALUES ({m.versao}, {_lit(m.nome)}, {_lit(m.sha256)}, {_lit(agora_iso)});")
        try:
            conn.executescript("BEGIN IMMEDIATE;\n" + sql + "\n" + registro + "\nCOMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        aplicadas.append(m)
    return aplicadas


def _lit(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def backup(conn: sqlite3.Connection, destino: Path, motivo: str, carimbo: str,
           pasta_config: Path | None = None) -> Path:
    """Cópia consistente do banco (API de backup do SQLite) e da configuração.

    Cria destino/<carimbo>_<motivo>/ com estudos.sqlite, os JSON de config e um manifesto.
    """
    motivo_seguro = re.sub(r"[^\w-]+", "-", motivo).strip("-") or "manual"
    base = destino / f"{carimbo}_{motivo_seguro}"
    pasta = base
    n = 2
    while pasta.exists():
        pasta = base.with_name(f"{base.name}_{n}")
        n += 1
    pasta.mkdir(parents=True)
    copia = sqlite3.connect(str(pasta / "estudos.sqlite"))
    try:
        conn.backup(copia)
    finally:
        copia.close()
    arquivos = {"estudos.sqlite": sha256_arquivo(pasta / "estudos.sqlite")}
    if pasta_config and pasta_config.is_dir():
        for arq in sorted(pasta_config.glob("*.json")):
            shutil.copy2(arq, pasta / arq.name)
            arquivos[arq.name] = sha256_arquivo(pasta / arq.name)
    (pasta / "manifesto.json").write_text(
        json.dumps({"motivo": motivo, "criado_em": carimbo, "sha256": arquivos},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    return pasta
