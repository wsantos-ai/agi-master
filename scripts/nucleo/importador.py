"""Validação e importação de propostas estruturadas (catálogo de tópicos e sessões).

Fluxo IA → script: o tutor gera JSON; este módulo valida tudo antes de gravar e grava
em uma única transação. Reimportar o mesmo arquivo não duplica nada (evento_id + hash).
"""
from __future__ import annotations

import copy
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from . import agendador
from .db import sha256_texto, transacao
from .tempo import validar_data, validar_data_ou_datahora

ROTULOS = ("acervo", "ext-oficial", "ext-secundaria", "modelo")
ORIGENS_QUESTAO = ("oficial", "terceiros", "gerada")
TIPOS_QUESTAO = ("multipla_escolha", "certo_errado", "discursiva")
STATUS_QUESTAO = ("rascunho", "validada", "suspensa", "contestada")
STATUS_CARTAO = ("rascunho", "ativo", "suspenso")
TIPOS_SESSAO = ("diagnostico", "estudo", "revisao", "simulado", "checkpoint")
CAUSAS = ("desconhecimento", "confusao_conceitos", "interpretacao", "calculo",
          "gestao_tempo", "desatencao", "transferencia")
# Disciplinas em que números e resultados experimentais (benchmarks, escalas, datas de lançamento)
# só saem de rascunho com fonte primária: 'acervo' (livro/paper no repositório) ou 'ext-oficial'
# (paper no arXiv, documentação oficial, model card). Ver CLAUDE.md, princípios 1 e 2.
DISCIPLINAS_FONTE_PRIMARIA = ("avaliacao", "escala")


class ErroValidacao(ValueError):
    def __init__(self, erros: list[str]):
        self.erros = erros
        super().__init__("\n".join(erros))


class ConflitoImportacao(ValueError):
    pass


@dataclass
class Contexto:
    agora_iso: str
    escada: list[int]
    politica_id: str
    politica_versao: str
    raiz: Path | None = None          # quando informado, confere se caminhos do acervo existem
    limiar_discursiva: float = 0.7    # fração da rubrica a partir da qual a discursiva conta como acerto


@dataclass
class Resumo:
    evento_id: str
    tipo: str
    status: str = "importado"        # importado | ja_importado
    contagens: dict = field(default_factory=dict)

    def somar(self, chave: str, n: int = 1) -> None:
        self.contagens[chave] = self.contagens.get(chave, 0) + n


# ---------------------------------------------------------------- utilidades

def _canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def identificar(payload: dict) -> tuple[str, str]:
    """Retorna (tipo, evento_id) da proposta."""
    if not isinstance(payload, dict):
        raise ErroValidacao(["o arquivo deve conter um objeto JSON"])
    if payload.get("tipo") == "sessao":
        ev = payload.get("evento_id")
        if not isinstance(ev, str) or not ev.strip():
            raise ErroValidacao(["sessao: evento_id obrigatório"])
        return "sessao", ev
    if all(k in payload for k in ("areas", "disciplinas", "topicos")):
        versao = payload.get("versao")
        if not versao:
            raise ErroValidacao(["catálogo: campo 'versao' obrigatório"])
        return "catalogo", f"catalogo-topicos:{versao}"
    raise ErroValidacao(["tipo de proposta não reconhecido (esperado catálogo ou tipo='sessao')"])


def situacao(conn: sqlite3.Connection, payload: dict) -> str:
    """'nova', 'ja_importado' ou levanta ConflitoImportacao."""
    _, evento = identificar(payload)
    row = conn.execute("SELECT sha256 FROM importacoes WHERE evento_id = ?", (evento,)).fetchone()
    if row is None:
        return "nova"
    if row["sha256"] == sha256_texto(_canon(payload)):
        return "ja_importado"
    raise ConflitoImportacao(
        f"o evento {evento!r} já foi importado com outro conteúdo; "
        "use um novo evento_id (e novas versões das questões) para correções")


def importar(conn: sqlite3.Connection, payload: dict, ctx: Contexto,
             arquivo: str | None = None) -> Resumo:
    tipo, evento = identificar(payload)
    if situacao(conn, payload) == "ja_importado":
        return Resumo(evento, tipo, status="ja_importado")
    hash_payload = sha256_texto(_canon(payload))
    payload = copy.deepcopy(payload)   # a validação normaliza campos; o hash é do original
    resumo = Resumo(evento, tipo)
    with transacao(conn):
        if tipo == "catalogo":
            _importar_catalogo(conn, payload, ctx, resumo)
        else:
            _importar_sessao(conn, payload, ctx, resumo)
        conn.execute(
            "INSERT INTO importacoes (evento_id, tipo, arquivo, sha256, importado_em, resumo_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (evento, tipo, arquivo, hash_payload, ctx.agora_iso,
             _canon(resumo.contagens)))
    return resumo


def _registrar_alteracao(conn, ctx, tabela, registro_id, antes, depois, motivo):
    conn.execute(
        "INSERT INTO alteracoes (tabela, registro_id, antes_json, depois_json, motivo, alterado_em) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (tabela, registro_id, _canon(antes), _canon(depois), motivo, ctx.agora_iso))


def _upsert(conn, ctx, resumo, tabela, chave, valores: dict, motivo):
    """Insere ou atualiza uma linha do catálogo, registrando mudanças em alteracoes."""
    atual = conn.execute(f"SELECT * FROM {tabela} WHERE id = ?", (chave,)).fetchone()
    if atual is None:
        cols = ["id", *valores]
        conn.execute(f"INSERT INTO {tabela} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                     (chave, *valores.values()))
        resumo.somar(f"{tabela}_novos")
        return
    antes = {k: atual[k] for k in valores}
    if antes != valores:
        sets = ", ".join(f"{k} = ?" for k in valores)
        conn.execute(f"UPDATE {tabela} SET {sets} WHERE id = ?", (*valores.values(), chave))
        _registrar_alteracao(conn, ctx, tabela, chave, antes, valores, motivo)
        resumo.somar(f"{tabela}_atualizados")
    else:
        resumo.somar(f"{tabela}_sem_mudanca")


# ---------------------------------------------------------------- catálogo

def _importar_catalogo(conn, p, ctx, resumo):
    erros = []
    origem = p.get("origem") or "desconhecida"
    status = p.get("status") or "desconhecido"
    areas = {a.get("id"): a for a in p["areas"]}
    discs = {d.get("id"): d for d in p["disciplinas"]}
    for a in p["areas"]:
        if not a.get("id") or not a.get("nome"):
            erros.append(f"área sem id/nome: {a}")
    for d in p["disciplinas"]:
        if not d.get("id") or not d.get("nome"):
            erros.append(f"disciplina sem id/nome: {d}")
        ars = d.get("area")
        for ar in ([ars] if isinstance(ars, str) else (ars or [])):
            if ar not in areas:
                erros.append(f"disciplina {d.get('id')}: área desconhecida {ar!r}")
    vistos = set()
    for t in p["topicos"]:
        tid = t.get("id")
        if not tid or not t.get("nome"):
            erros.append(f"tópico sem id/nome: {t}")
        if tid in vistos:
            erros.append(f"tópico duplicado: {tid}")
        vistos.add(tid)
        if t.get("disciplina") not in discs:
            erros.append(f"tópico {tid}: disciplina desconhecida {t.get('disciplina')!r}")
        for pre in t.get("prerequisitos", []):
            if pre not in vistos and pre not in {x.get("id") for x in p["topicos"]}:
                erros.append(f"tópico {tid}: pré-requisito desconhecido {pre!r}")
        if "ativo" in t and not isinstance(t["ativo"], bool):
            erros.append(f"tópico {tid}: 'ativo' deve ser true ou false")
    if erros:
        raise ErroValidacao(erros)

    # Áreas e tópicos podem sobrescrever origem/status do catálogo (ex.: tópico que saiu do edital
    # novo continua com origem no edital antigo e fica inativo, sem perder o histórico).
    motivo = f"importação do catálogo {p.get('versao')}"
    for a in p["areas"]:
        _upsert(conn, ctx, resumo, "areas", a["id"],
                {"nome": a["nome"], "questoes_edital": a.get("questoes_edital"),
                 "origem": a.get("origem", origem), "status": a.get("status", status)}, motivo)
    for d in p["disciplinas"]:
        _upsert(conn, ctx, resumo, "disciplinas", d["id"],
                {"nome": d["nome"], "alerta": d.get("alerta")}, motivo)
        ars = d.get("area")
        for ar in ([ars] if isinstance(ars, str) else (ars or [])):
            conn.execute("INSERT OR IGNORE INTO disciplina_areas VALUES (?, ?)", (d["id"], ar))
        for cam in d.get("acervo", []):
            conn.execute("INSERT OR IGNORE INTO disciplina_acervo VALUES (?, ?)", (d["id"], cam))
    for t in p["topicos"]:
        _upsert(conn, ctx, resumo, "topicos", t["id"],
                {"disciplina_id": t["disciplina"], "nome": t["nome"], "alerta": t.get("alerta"),
                 "item_edital": t.get("item_edital"), "origem": t.get("origem", origem),
                 "status": t.get("status", status), "ativo": 1 if t.get("ativo", True) else 0}, motivo)
    for t in p["topicos"]:
        for pre in t.get("prerequisitos", []):
            conn.execute("INSERT OR IGNORE INTO topico_prerequisitos VALUES (?, ?)", (t["id"], pre))


# ---------------------------------------------------------------- sessão

def _validar_fontes(fontes, onde, erros, ctx) -> list[dict]:
    if not isinstance(fontes, list) or not fontes:
        erros.append(f"{onde}: ao menos uma fonte é obrigatória")
        return []
    saida = []
    for i, f in enumerate(fontes):
        rot = f.get("rotulo")
        if rot not in ROTULOS:
            erros.append(f"{onde}: fonte {i} com rótulo inválido {rot!r}")
            continue
        if rot == "acervo":
            if not f.get("caminho") or not f.get("localizador"):
                erros.append(f"{onde}: fonte do acervo exige 'caminho' e 'localizador'")
            elif ctx.raiz is not None and not (ctx.raiz / f["caminho"]).exists():
                erros.append(f"{onde}: arquivo do acervo não encontrado: {f['caminho']}")
        if rot in ("ext-oficial", "ext-secundaria") and not f.get("url"):
            erros.append(f"{onde}: fonte externa exige 'url'")
        saida.append(f)
    return saida


def _pode_sair_de_rascunho(fontes, disciplina) -> tuple[bool, str]:
    rotulos = {f.get("rotulo") for f in fontes}
    if disciplina in DISCIPLINAS_FONTE_PRIMARIA:
        if not rotulos & {"acervo", "ext-oficial"}:
            return False, "resultado experimental exige fonte primária ('acervo' ou 'ext-oficial')"
    elif not rotulos - {"modelo"}:
        return False, "só há fonte 'modelo' (não verificada)"
    return True, ""


def _disciplina_do_topico(conn, topico_id):
    row = conn.execute("SELECT disciplina_id FROM topicos WHERE id = ?", (topico_id,)).fetchone()
    return row["disciplina_id"] if row else None


_CE = {"C": "C", "CERTO": "C", "V": "C", "VERDADEIRO": "C",
       "E": "E", "ERRADO": "E", "F": "E", "FALSO": "E"}


def _normalizar_resposta(tipo: str, resposta: str) -> str:
    if tipo == "discursiva":
        return str(resposta).strip()
    r = str(resposta).strip().upper()
    if tipo == "certo_errado":
        if r not in _CE:
            raise ValueError(f"resposta certo/errado inválida: {resposta!r}")
        return _CE[r]
    return r


def _importar_sessao(conn, p, ctx, resumo):
    erros: list[str] = []
    s = p.get("sessao") or {}
    for campo in ("id", "data", "tipo", "titulo"):
        if not s.get(campo):
            erros.append(f"sessao.{campo} obrigatório")
    if s.get("tipo") and s["tipo"] not in TIPOS_SESSAO:
        erros.append(f"sessao.tipo inválido: {s['tipo']!r}")
    if s.get("data"):
        try:
            validar_data(s["data"], "sessao.data")
        except ValueError as e:
            erros.append(str(e))
    mm = s.get("minutos_medidos")
    if mm is not None and (not isinstance(mm, int) or mm < 0):
        erros.append("sessao.minutos_medidos deve ser inteiro >= 0 ou null (desconhecido)")

    # --- questões
    questoes = {}
    for q in p.get("questoes", []):
        qid = q.get("id")
        onde = f"questão {qid}"
        if not qid:
            erros.append("questão sem id")
            continue
        q.setdefault("versao", 1)
        if q.get("origem") not in ORIGENS_QUESTAO:
            erros.append(f"{onde}: origem inválida {q.get('origem')!r}")
        if q.get("origem") == "gerada" and any(q.get(k) for k in ("banca", "orgao", "ano")):
            erros.append(f"{onde}: questão gerada não pode ser atribuída a banca/órgão/ano")
        if q.get("origem") == "oficial" and not (q.get("banca") and q.get("ano")):
            erros.append(f"{onde}: questão oficial exige banca e ano verificáveis")
        if q.get("tipo") not in TIPOS_QUESTAO:
            erros.append(f"{onde}: tipo inválido {q.get('tipo')!r}")
        if not q.get("enunciado"):
            erros.append(f"{onde}: enunciado obrigatório")
        if q.get("status", "rascunho") not in STATUS_QUESTAO:
            erros.append(f"{onde}: status inválido")
        if q.get("fonte_gabarito") not in ("oficial", "acervo", "tutor"):
            erros.append(f"{onde}: fonte_gabarito deve ser oficial, acervo ou tutor")
        disc = _disciplina_do_topico(conn, q.get("topico"))
        if disc is None:
            erros.append(f"{onde}: tópico desconhecido {q.get('topico')!r} (importe o catálogo antes)")
        try:
            if q.get("tipo") == "multipla_escolha":
                alts = q.get("alternativas")
                if not isinstance(alts, dict) or len(alts) < 2:
                    raise ValueError("múltipla escolha exige 'alternativas' com 2 ou mais itens")
                q["alternativas"] = {k.strip().upper(): v for k, v in alts.items()}
            if q.get("tipo") in ("multipla_escolha", "certo_errado"):
                q["resposta"] = _normalizar_resposta(q["tipo"], q.get("resposta", ""))
                if q["tipo"] == "multipla_escolha" and q["resposta"] not in q["alternativas"]:
                    raise ValueError(f"gabarito {q['resposta']!r} não está entre as alternativas")
            elif not q.get("resposta"):
                raise ValueError("resposta obrigatória")
        except (ValueError, AttributeError) as e:
            erros.append(f"{onde}: {e}")
        fontes = _validar_fontes(q.get("fontes"), onde, erros, ctx)
        if q.get("status") == "validada" and disc:
            ok, motivo = _pode_sair_de_rascunho(fontes, disc)
            if not ok:
                erros.append(f"{onde}: não pode ser 'validada': {motivo}")
            if q.get("fonte_gabarito") == "tutor" and q.get("origem") != "gerada":
                erros.append(f"{onde}: gabarito dado pelo tutor para questão de terceiros "
                             "fica como rascunho até conferência")
        questoes[(qid, q["versao"])] = q

    # --- cartões
    cartoes = {}
    for c in p.get("cartoes", []):
        cid = c.get("id")
        onde = f"cartão {cid}"
        if not cid or not c.get("frente") or not c.get("verso"):
            erros.append(f"{onde}: id, frente e verso são obrigatórios")
            continue
        c.setdefault("status", "rascunho")
        if c["status"] not in STATUS_CARTAO:
            erros.append(f"{onde}: status inválido")
        disc = _disciplina_do_topico(conn, c.get("topico"))
        if disc is None:
            erros.append(f"{onde}: tópico desconhecido {c.get('topico')!r}")
        fontes = _validar_fontes(c.get("fontes"), onde, erros, ctx)
        if c["status"] == "ativo" and disc:
            ok, motivo = _pode_sair_de_rascunho(fontes, disc)
            if not ok:
                erros.append(f"{onde}: não pode ser 'ativo': {motivo}")
        cartoes[cid] = c

    # --- tentativas
    eventos_tent = {}
    for t in p.get("tentativas", []):
        ev = t.get("evento_id")
        onde = f"tentativa {ev}"
        if not ev:
            erros.append("tentativa sem evento_id")
            continue
        if ev in eventos_tent:
            erros.append(f"{onde}: evento_id repetido no arquivo")
        chave = (t.get("questao"), t.get("versao", 1))
        t["versao"] = chave[1]
        if chave not in questoes and not conn.execute(
                "SELECT 1 FROM questao_versoes WHERE questao_id = ? AND versao = ?", chave).fetchone():
            erros.append(f"{onde}: questão {chave[0]} v{chave[1]} desconhecida")
        try:
            t["respondida_em"] = validar_data_ou_datahora(t.get("respondida_em"), f"{onde}.respondida_em")
        except ValueError as e:
            erros.append(str(e))
        if t.get("confianca") not in (None, "alta", "media", "baixa"):
            erros.append(f"{onde}: confiança inválida")
        ts, to = t.get("tempo_segundos"), t.get("tempo_origem")
        if (ts is None) != (to is None) or (to is not None and to not in ("medido", "informado")):
            erros.append(f"{onde}: tempo_segundos e tempo_origem (medido|informado) vêm juntos; "
                         "tempo não medido fica null")
        if t.get("resposta") is None and not (t.get("nao_sei") or t.get("branco")):
            erros.append(f"{onde}: sem resposta; marque nao_sei ou branco")
        if chave in questoes:
            tipo_q = questoes[chave].get("tipo")
        else:
            row = conn.execute("SELECT tipo FROM questao_versoes WHERE questao_id = ? AND versao = ?",
                               chave).fetchone()
            tipo_q = row["tipo"] if row else None
        rub = t.get("rubrica")
        if tipo_q == "discursiva" and t.get("resposta") is not None:
            try:
                nota, maxima = float(rub["nota"]), float(rub["maxima"])
                if maxima <= 0 or not 0 <= nota <= maxima:
                    raise ValueError
            except (TypeError, KeyError, ValueError):
                erros.append(f"{onde}: discursiva respondida exige 'rubrica': {{'nota': x, 'maxima': y}}, "
                             "com 0 <= x <= y e y > 0")
        elif rub is not None and tipo_q is not None:
            erros.append(f"{onde}: 'rubrica' só se aplica a discursiva respondida")
        eventos_tent[ev] = t

    # --- erros (caderno)
    for e in p.get("erros", []):
        onde = f"erro da tentativa {e.get('tentativa_evento')}"
        if e.get("tentativa_evento") not in eventos_tent and not conn.execute(
                "SELECT 1 FROM tentativas WHERE evento_id = ?", (e.get("tentativa_evento"),)).fetchone():
            erros.append(f"{onde}: tentativa desconhecida")
        if e.get("causa") not in (None, *CAUSAS):
            erros.append(f"{onde}: causa inválida {e.get('causa')!r} (use {', '.join(CAUSAS)})")

    # --- revisões
    for r in p.get("revisoes", []):
        onde = f"revisão {r.get('evento_id')}"
        if not r.get("evento_id"):
            erros.append("revisão sem evento_id")
        if r.get("avaliacao") not in agendador.AVALIACOES:
            erros.append(f"{onde}: avaliação inválida")
        if r.get("avaliacao_origem", "estudante") not in ("estudante", "tutor_inferida"):
            erros.append(f"{onde}: avaliacao_origem inválida")
        try:
            r["revisado_em"] = validar_data_ou_datahora(r.get("revisado_em"), f"{onde}.revisado_em")
        except ValueError as e:
            erros.append(str(e))
        cid = r.get("cartao")
        status = cartoes[cid]["status"] if cid in cartoes else None
        if status is None:
            row = conn.execute("SELECT status FROM cartoes WHERE id = ?", (cid,)).fetchone()
            status = row["status"] if row else None
        if status is None:
            erros.append(f"{onde}: cartão desconhecido {cid!r}")
        elif status != "ativo":
            erros.append(f"{onde}: cartão {cid} está '{status}'; só cartões ativos são revisados")

    if erros:
        raise ErroValidacao(erros)

    # ------------------------------------------------ gravação (dentro da transação)
    _gravar_sessao(conn, s, ctx, resumo)
    for (qid, versao), q in questoes.items():
        _gravar_questao(conn, q, ctx, resumo)
    for t in sorted(eventos_tent.values(), key=lambda x: x["respondida_em"]):
        _gravar_tentativa(conn, t, s.get("id"), ctx, resumo)
    for e in p.get("erros", []):
        _gravar_erro(conn, e, ctx, resumo)
    for c in cartoes.values():
        _gravar_cartao(conn, c, s.get("id"), ctx, resumo)
    for r in sorted(p.get("revisoes", []), key=lambda x: x["revisado_em"]):
        registrar_revisao(conn, ctx, r["evento_id"], r["cartao"], r["avaliacao"],
                          r["revisado_em"], r.get("avaliacao_origem", "estudante"),
                          s.get("id"), resumo=resumo, em_transacao=True)


def _igual_ou_conflito(atual: dict, novo: dict, onde: str) -> None:
    dif = [k for k in novo if atual.get(k) != novo[k]]
    if dif:
        raise ConflitoImportacao(f"{onde} já existe com conteúdo diferente em {dif}; "
                                 "use novo id ou nova versão")


def _gravar_sessao(conn, s, ctx, resumo):
    valores = {"data": s["data"], "tipo": s["tipo"], "titulo": s["titulo"],
               "plano_ref": s.get("plano_ref"), "minutos_medidos": s.get("minutos_medidos"),
               "observacao": s.get("observacao"), "registro_md": s.get("registro_md")}
    atual = conn.execute("SELECT * FROM sessoes WHERE id = ?", (s["id"],)).fetchone()
    if atual:
        _igual_ou_conflito(dict(atual), valores, f"sessão {s['id']}")
        return
    conn.execute("INSERT INTO sessoes (id, data, tipo, titulo, plano_ref, minutos_medidos, observacao, "
                 "registro_md, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 (s["id"], *valores.values(), ctx.agora_iso))
    resumo.somar("sessoes")


def _gravar_questao(conn, q, ctx, resumo):
    cab = {"origem": q["origem"], "banca_declarada": q.get("banca"), "orgao": q.get("orgao"),
           "cargo": q.get("cargo"), "ano": q.get("ano")}
    atual = conn.execute("SELECT * FROM questoes WHERE id = ?", (q["id"],)).fetchone()
    if atual:
        _igual_ou_conflito(dict(atual), cab, f"questão {q['id']}")
    else:
        conn.execute("INSERT INTO questoes (id, origem, banca_declarada, orgao, cargo, ano, criado_em) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)", (q["id"], *cab.values(), ctx.agora_iso))
        resumo.somar("questoes")
    alts = _canon(q["alternativas"]) if q.get("alternativas") else None
    ver = {"topico_id": q["topico"], "tipo": q["tipo"], "enunciado": q["enunciado"],
           "alternativas_json": alts, "resposta": q["resposta"], "fonte_gabarito": q["fonte_gabarito"],
           "justificativa": q.get("justificativa"), "dificuldade": q.get("dificuldade"),
           "status": q.get("status", "rascunho"), "motivo_versao": q.get("motivo_versao")}
    atual_v = conn.execute("SELECT * FROM questao_versoes WHERE questao_id = ? AND versao = ?",
                           (q["id"], q["versao"])).fetchone()
    if atual_v:
        _igual_ou_conflito(dict(atual_v), ver, f"questão {q['id']} v{q['versao']}")
        return
    conn.execute(f"INSERT INTO questao_versoes (questao_id, versao, {', '.join(ver)}, criado_em) "
                 f"VALUES (?, ?, {', '.join('?' * len(ver))}, ?)",
                 (q["id"], q["versao"], *ver.values(), ctx.agora_iso))
    for f in q["fontes"]:
        conn.execute("INSERT INTO questao_fontes (questao_id, versao, rotulo, caminho_rel, localizador, "
                     "url, consultado_em, nota) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (q["id"], q["versao"], f["rotulo"], f.get("caminho"), f.get("localizador"),
                      f.get("url"), f.get("consultado_em"), f.get("nota")))
    resumo.somar("questao_versoes")


def _gravar_tentativa(conn, t, sessao_id, ctx, resumo):
    qv = conn.execute("SELECT tipo, resposta FROM questao_versoes WHERE questao_id = ? AND versao = ?",
                      (t["questao"], t["versao"])).fetchone()
    nota = maxima = None
    if t.get("resposta") is None:
        resposta, resultado = None, ("nao_sei" if t.get("nao_sei") else "branco")
    elif qv["tipo"] == "discursiva":
        resposta = _normalizar_resposta(qv["tipo"], t["resposta"])
        nota, maxima = float(t["rubrica"]["nota"]), float(t["rubrica"]["maxima"])
        resultado = "acerto" if nota / maxima >= ctx.limiar_discursiva else "erro"
    else:
        resposta = _normalizar_resposta(qv["tipo"], t["resposta"])
        resultado = "acerto" if resposta == qv["resposta"] else "erro"
    existente = conn.execute("SELECT * FROM tentativas WHERE evento_id = ?", (t["evento_id"],)).fetchone()
    if existente:
        _igual_ou_conflito(dict(existente),
                           {"questao_id": t["questao"], "questao_versao": t["versao"],
                            "resposta": resposta, "respondida_em": t["respondida_em"]},
                           f"tentativa {t['evento_id']}")
        resumo.somar("tentativas_repetidas_ignoradas")
        return
    posterior = conn.execute(
        "SELECT evento_id FROM tentativas WHERE questao_id = ? AND respondida_em > ?",
        (t["questao"], t["respondida_em"])).fetchone()
    if posterior:
        raise ConflitoImportacao(
            f"tentativa {t['evento_id']}: já existe tentativa posterior ({posterior['evento_id']}) "
            "da mesma questão; importe as tentativas em ordem cronológica")
    anterior = conn.execute("SELECT 1 FROM tentativas WHERE questao_id = ?", (t["questao"],)).fetchone()
    conn.execute(
        "INSERT INTO tentativas (evento_id, questao_id, questao_versao, sessao_id, respondida_em, resposta, "
        "resultado, confianca, ajuda, ajuda_descricao, tempo_segundos, tempo_origem, primeira_tentativa, "
        "rubrica_nota, rubrica_maxima, observacao, registrado_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (t["evento_id"], t["questao"], t["versao"], t.get("sessao", sessao_id), t["respondida_em"],
         resposta, resultado, t.get("confianca"), 1 if t.get("ajuda") else 0, t.get("ajuda_descricao"),
         t.get("tempo_segundos"), t.get("tempo_origem"), 0 if anterior else 1, nota, maxima,
         t.get("observacao"), ctx.agora_iso))
    resumo.somar(f"tentativas_{resultado}")


def _gravar_erro(conn, e, ctx, resumo):
    tent = conn.execute("SELECT id, resultado FROM tentativas WHERE evento_id = ?",
                        (e["tentativa_evento"],)).fetchone()
    if tent["resultado"] not in ("erro", "nao_sei", "branco"):
        raise ErroValidacao([f"erro da tentativa {e['tentativa_evento']}: a tentativa foi um acerto"])
    if conn.execute("SELECT 1 FROM erros WHERE tentativa_id = ?", (tent["id"],)).fetchone():
        resumo.somar("erros_ja_registrados")
        return
    conn.execute(
        "INSERT INTO erros (tentativa_id, causa, causa_confirmada, explicacao, fonte, acao_corretiva, "
        "estado, criado_em, atualizado_em) VALUES (?, ?, ?, ?, ?, ?, 'aberto', ?, ?)",
        (tent["id"], e.get("causa"), 1 if e.get("causa_confirmada") else 0, e.get("explicacao"),
         e.get("fonte"), e.get("acao_corretiva"), ctx.agora_iso, ctx.agora_iso))
    resumo.somar("erros")


def _gravar_cartao(conn, c, sessao_id, ctx, resumo):
    valores = {"topico_id": c["topico"], "tipo": c.get("tipo", "pergunta_resposta"),
               "frente": c["frente"], "verso": c["verso"], "explicacao": c.get("explicacao"),
               "status": c["status"]}
    atual = conn.execute("SELECT * FROM cartoes WHERE id = ?", (c["id"],)).fetchone()
    if atual:
        if atual["status"] == "rascunho" and valores["status"] == "ativo":
            _promover_cartao(conn, dict(atual), valores, c, ctx, resumo)
            return
        _igual_ou_conflito(dict(atual), valores, f"cartão {c['id']}")
        return
    try:
        conn.execute("INSERT INTO cartoes (id, topico_id, tipo, frente, verso, explicacao, status, "
                     "sessao_origem_id, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (c["id"], *valores.values(), c.get("sessao", sessao_id),
                      c.get("criado_em", ctx.agora_iso)))
    except sqlite3.IntegrityError as exc:
        raise ConflitoImportacao(f"cartão {c['id']}: já existe cartão com a mesma frente no tópico") from exc
    for f in c["fontes"]:
        conn.execute("INSERT INTO cartao_fontes (cartao_id, rotulo, caminho_rel, localizador, url, "
                     "consultado_em, nota) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (c["id"], f["rotulo"], f.get("caminho"), f.get("localizador"), f.get("url"),
                      f.get("consultado_em"), f.get("nota")))
    resumo.somar(f"cartoes_{c['status']}")


def _promover_cartao(conn, atual, valores, c, ctx, resumo):
    """Rascunho → ativo depois de encontrada fonte verificável.

    Tópico, tipo e frente não mudam (senão é outro cartão). Verso e explicação podem ser
    ajustados. As fontes novas são acrescentadas às antigas. Tudo fica em alteracoes."""
    imutaveis = [k for k in ("topico_id", "tipo", "frente") if atual[k] != valores[k]]
    if imutaveis:
        raise ConflitoImportacao(f"cartão {c['id']}: a promoção não pode mudar {imutaveis}; "
                                 "use um novo id")
    existentes = {(f["rotulo"], f["caminho_rel"], f["localizador"], f["url"]) for f in conn.execute(
        "SELECT rotulo, caminho_rel, localizador, url FROM cartao_fontes WHERE cartao_id = ?", (c["id"],))}
    novas = [f for f in c["fontes"]
             if (f["rotulo"], f.get("caminho"), f.get("localizador"), f.get("url")) not in existentes]
    conn.execute("UPDATE cartoes SET status = ?, verso = ?, explicacao = ? WHERE id = ?",
                 (valores["status"], valores["verso"], valores["explicacao"], c["id"]))
    for f in novas:
        conn.execute("INSERT INTO cartao_fontes (cartao_id, rotulo, caminho_rel, localizador, url, "
                     "consultado_em, nota) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (c["id"], f["rotulo"], f.get("caminho"), f.get("localizador"), f.get("url"),
                      f.get("consultado_em"), f.get("nota")))
    campos = ("status", "verso", "explicacao")
    _registrar_alteracao(conn, ctx, "cartoes", c["id"],
                         {k: atual[k] for k in campos},
                         {**{k: valores[k] for k in campos}, "fontes_acrescentadas": novas},
                         c.get("motivo_alteracao") or "promoção de rascunho para ativo")
    resumo.somar("cartoes_promovidos")


# ---------------------------------------------------------------- revisão de cartão

def registrar_revisao(conn, ctx: Contexto, evento_id: str, cartao_id: str, avaliacao: str,
                      revisado_em: str, avaliacao_origem: str = "estudante",
                      sessao_id: str | None = None, resumo: Resumo | None = None,
                      em_transacao: bool = False) -> dict:
    """Registra uma revisão e calcula a próxima data. Reenviar o mesmo evento_id não duplica."""
    revisado_em = validar_data_ou_datahora(revisado_em, "revisado_em")
    data_rev = date.fromisoformat(revisado_em[:10])

    def _executar():
        ja = conn.execute("SELECT * FROM revisoes WHERE evento_id = ?", (evento_id,)).fetchone()
        if ja:
            if ja["cartao_id"] != cartao_id or ja["avaliacao"] != avaliacao:
                raise ConflitoImportacao(f"revisão {evento_id} já registrada com outro conteúdo")
            if resumo:
                resumo.somar("revisoes_repetidas_ignoradas")
            return dict(ja) | {"repetida": True}
        cartao = conn.execute("SELECT status FROM cartoes WHERE id = ?", (cartao_id,)).fetchone()
        if cartao is None:
            raise ErroValidacao([f"cartão desconhecido: {cartao_id}"])
        if cartao["status"] != "ativo":
            raise ErroValidacao([f"cartão {cartao_id} está '{cartao['status']}'; só ativos são revisados"])
        estado = conn.execute("SELECT estagio, ultima_revisao FROM v_agenda_cartoes WHERE cartao_id = ?",
                              (cartao_id,)).fetchone()
        if estado["ultima_revisao"] and estado["ultima_revisao"] > data_rev.isoformat():
            raise ErroValidacao([f"cartão {cartao_id}: já há revisão posterior a {data_rev}"])
        res = agendador.proxima_revisao(estado["estagio"], avaliacao, ctx.escada, data_rev)
        conn.execute(
            "INSERT INTO revisoes (evento_id, cartao_id, revisado_em, data_revisao, avaliacao, "
            "avaliacao_origem, estagio_antes, estagio_depois, intervalo_dias, vence_em, politica_id, "
            "politica_versao, sessao_id, registrado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (evento_id, cartao_id, revisado_em, data_rev.isoformat(), avaliacao, avaliacao_origem,
             estado["estagio"], res.estagio, res.intervalo_dias, res.vence_em.isoformat(),
             ctx.politica_id, ctx.politica_versao, sessao_id, ctx.agora_iso))
        if resumo:
            resumo.somar("revisoes")
        return {"evento_id": evento_id, "cartao_id": cartao_id, "estagio_antes": estado["estagio"],
                "estagio_depois": res.estagio, "intervalo_dias": res.intervalo_dias,
                "vence_em": res.vence_em.isoformat(), "repetida": False}

    if em_transacao:
        return _executar()
    with transacao(conn):
        return _executar()


# ---------------------------------------------------------------- causa de erro

def atualizar_causa_erro(conn, ctx: Contexto, tentativa_evento: str, causa: str,
                         confirmada: bool = True, motivo: str | None = None) -> dict:
    """Atualiza a causa de um erro já gravado, localizado pelo evento da tentativa.

    A tentativa não muda (é imutável). O estado anterior do erro fica em `alteracoes`.
    Repetir o mesmo comando não grava nada de novo."""
    if causa not in CAUSAS:
        raise ErroValidacao([f"causa inválida {causa!r} (use {', '.join(CAUSAS)})"])
    with transacao(conn):
        erro = conn.execute(
            "SELECT e.* FROM erros e JOIN tentativas t ON t.id = e.tentativa_id WHERE t.evento_id = ?",
            (tentativa_evento,)).fetchone()
        if erro is None:
            existe = conn.execute("SELECT 1 FROM tentativas WHERE evento_id = ?",
                                  (tentativa_evento,)).fetchone()
            msg = ("a tentativa não tem erro registrado no caderno" if existe
                   else "tentativa desconhecida")
            raise ErroValidacao([f"{tentativa_evento}: {msg}"])
        conf = 1 if confirmada else 0
        antes = {"causa": erro["causa"], "causa_confirmada": erro["causa_confirmada"]}
        depois = {"causa": causa, "causa_confirmada": conf}
        if antes == depois:
            return {"erro_id": erro["id"], "antes": antes, "depois": depois, "alterado": False}
        conn.execute("UPDATE erros SET causa = ?, causa_confirmada = ?, atualizado_em = ? WHERE id = ?",
                     (causa, conf, ctx.agora_iso, erro["id"]))
        _registrar_alteracao(conn, ctx, "erros", str(erro["id"]), antes, depois,
                             motivo or f"causa do erro de {tentativa_evento} "
                             + ("confirmada com o estudante" if conf else "atualizada"))
    return {"erro_id": erro["id"], "antes": antes, "depois": depois, "alterado": True}
