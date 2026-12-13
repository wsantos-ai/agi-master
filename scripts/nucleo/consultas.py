"""Consultas de leitura: fila de revisão, desempenho e diagnóstico."""
from __future__ import annotations

import sqlite3
from datetime import date


def taxa(num: int, den: int) -> str:
    """Proporção legível; denominador zero vira 'sem dados'."""
    if not den:
        return "sem dados"
    return f"{num}/{den} ({100 * num / den:.0f}%)"


def cartoes_devidos(conn: sqlite3.Connection, data: date, limite_novos: int):
    """Retorna (vencidos, novos_liberados, novos_excedentes).

    Só cartões ativos de tópicos ativos entram na fila; rascunhos dependem de fonte verificável
    e tópicos fora do edital vigente ficam fora (o histórico é mantido).
    O limite de novos considera os cartões novos já avaliados pela primeira vez nesse dia.
    """
    rows = conn.execute(
        "SELECT a.*, c.frente FROM v_agenda_cartoes a JOIN cartoes c ON c.id = a.cartao_id "
        "JOIN topicos t ON t.id = c.topico_id "
        "WHERE a.status = 'ativo' AND t.ativo = 1 AND a.vence_em <= ? ORDER BY a.vence_em, a.cartao_id",
        (data.isoformat(),)).fetchall()
    vencidos = [r for r in rows if not r["novo"]]
    novos = [r for r in rows if r["novo"]]
    ja_hoje = conn.execute(
        "SELECT COUNT(*) FROM revisoes WHERE estagio_antes IS NULL AND data_revisao = ?",
        (data.isoformat(),)).fetchone()[0]
    vagas = max(0, limite_novos - ja_hoje)
    return vencidos, novos[:vagas], max(0, len(novos) - vagas)


def desempenho_por_topico(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT qv.topico_id AS topico, q.origem AS origem,
                  COUNT(DISTINCT t.questao_id)                          AS questoes_unicas,
                  COUNT(*)                                              AS tentativas,
                  SUM(t.resultado = 'acerto')                           AS acertos,
                  SUM(t.resultado = 'erro')                             AS erros,
                  SUM(t.resultado IN ('nao_sei', 'branco'))             AS sem_resposta,
                  SUM(t.primeira_tentativa)                             AS primeiras,
                  SUM(t.primeira_tentativa AND t.resultado = 'acerto' AND NOT t.ajuda) AS primeiras_acerto_indep,
                  SUM(t.resultado = 'acerto' AND t.ajuda)               AS acertos_assistidos
           FROM tentativas t
           JOIN questao_versoes qv ON qv.questao_id = t.questao_id AND qv.versao = t.questao_versao
           JOIN questoes q ON q.id = t.questao_id
           GROUP BY qv.topico_id, q.origem
           ORDER BY qv.topico_id, q.origem""").fetchall()


def erros_sem_causa_confirmada(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Erros do caderno cuja causa ainda não foi confirmada com o estudante."""
    return conn.execute(
        "SELECT t.evento_id, t.questao_id, t.respondida_em, e.causa, e.explicacao "
        "FROM erros e JOIN tentativas t ON t.id = e.tentativa_id "
        "WHERE e.causa_confirmada = 0 ORDER BY t.respondida_em, t.evento_id").fetchall()


def fase_atual(fases: list[dict], hoje: date) -> dict | None:
    """Fase do currículo cujo intervalo [inicio, fim] contém hoje (datas AAAA-MM-DD)."""
    h = hoje.isoformat()
    for f in fases:
        if f.get("inicio") and f.get("fim") and f["inicio"] <= h <= f["fim"]:
            return f
    return None


def _contagem(conn, sql, params=()):
    return {r[0]: r[1] for r in conn.execute(sql, params)}


def diagnostico(conn: sqlite3.Connection, perfil: dict, hoje: date, limite_novos: int) -> list[str]:
    linhas: list[str] = []
    add = linhas.append

    add("## Configuração")
    mest = (perfil or {}).get("mestrado", {})
    inicio = mest.get("inicio_rotina")
    add(f"- Programa: {mest.get('nome', 'desconhecido')}")
    add(f"- Início da rotina diária: {inicio or 'desconhecido'}")
    fase = fase_atual(mest.get("fases") or [], hoje)
    if fase:
        add(f"- Fase atual: {fase['id']} ({fase['nome']}), de {fase['inicio']} a {fase['fim']}")
    elif inicio and hoje.isoformat() < inicio:
        add("- Fase atual: rotina ainda não começou")
    else:
        add("- Fase atual: fora do calendário configurado (revise config/perfil.json)")
    plano = mest.get("plano_vigente")
    add(f"- Plano vigente: {plano or 'nenhum'}")
    nao_av = ((perfil or {}).get("nivel_percebido") or {}).get("nao_avaliados") or []
    if nao_av:
        add(f"- Nível autodeclarado ausente: {', '.join(nao_av)}")

    add("")
    add("## Banco")
    versao = conn.execute("SELECT MAX(versao) FROM schema_migracoes").fetchone()[0]
    add(f"- Esquema: migração {versao:04d}" if versao else "- Esquema: sem migrações")
    n_todos = conn.execute("SELECT COUNT(*) FROM topicos").fetchone()[0]
    n_top = conn.execute("SELECT COUNT(*) FROM topicos WHERE ativo = 1").fetchone()[0]
    add(f"- Tópicos no catálogo: {n_top} ativos"
        + (f" ({n_todos - n_top} inativos, fora do currículo vigente)" if n_todos > n_top else ""))
    if n_todos == 0:
        add("  → importe o catálogo: python scripts/estudos.py importar conteudos/mapa-topicos.json")
    n_fontes = conn.execute("SELECT COUNT(*) FROM fontes").fetchone()[0]
    add(f"- Fontes indexadas: {n_fontes}" + ("" if n_fontes else " (comando indexar ainda não implementado)"))

    add("")
    add("## Questões")
    por_origem = conn.execute(
        "SELECT q.origem, qv.status, COUNT(*) FROM questao_versoes qv JOIN questoes q ON q.id = qv.questao_id "
        "GROUP BY 1, 2 ORDER BY 1, 2").fetchall()
    if not por_origem:
        add("- Nenhuma questão registrada")
    for o, s, n in por_origem:
        add(f"- {o} / {s}: {n} versão(ões)")

    add("")
    add("## Desempenho por tópico (primeira tentativa, sem ajuda)")
    desemp = desempenho_por_topico(conn)
    if not desemp:
        add("- Sem tentativas: desempenho não avaliado")
    else:
        add("| Tópico | Origem | Questões únicas | Tentativas | 1ª tentativa: acerto independente | Erros | Não sei/branco |")
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for r in desemp:
            add(f"| {r['topico']} | {r['origem']} | {r['questoes_unicas']} | {r['tentativas']} | "
                f"{taxa(r['primeiras_acerto_indep'], r['primeiras'])} | {r['erros']} | {r['sem_resposta']} |")
        avaliados = {r["topico"] for r in desemp}
        ativos = {r[0] for r in conn.execute("SELECT id FROM topicos WHERE ativo = 1")}
        add(f"- Tópicos ativos ainda não avaliados por questões: {len(ativos - avaliados)} de {n_top}")
        add("- Amostras pequenas não medem domínio. Discursivas contam como acerto a partir do limiar "
            "da rubrica em config/politicas.json.")

    add("")
    add("## Caderno de erros")
    est = _contagem(conn, "SELECT estado, COUNT(*) FROM erros GROUP BY estado")
    sem_causa = conn.execute("SELECT COUNT(*) FROM erros WHERE causa_confirmada = 0").fetchone()[0]
    add(f"- Abertos: {est.get('aberto', 0)} · revisados: {est.get('revisado', 0)} · superados: {est.get('superado', 0)}")
    add(f"- Causa ainda não confirmada com o estudante: {sem_causa}")

    add("")
    add("## Flashcards")
    st = _contagem(conn, "SELECT status, COUNT(*) FROM cartoes GROUP BY status")
    add(f"- Ativos: {st.get('ativo', 0)} · rascunho (aguardam fonte verificável): {st.get('rascunho', 0)} · "
        f"suspensos: {st.get('suspenso', 0)}")
    venc, novos, exced = cartoes_devidos(conn, hoje, limite_novos)
    add(f"- Para {hoje.isoformat()}: {len(venc)} vencido(s), {len(novos)} novo(s) liberado(s)"
        + (f", {exced} novo(s) acima do limite diário" if exced else ""))
    return linhas
