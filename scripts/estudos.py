#!/usr/bin/env python3
"""CLI do sistema de estudos do mestrado em AGI. Uso: python scripts/estudos.py <subcomando> [opções]

Adaptado do sistema do projeto abdi-concurso em 2026-12-11.
Subcomandos implementados: iniciar, importar, revisar, erro, diagnostico, backup.
A rotina diária e o simulado de sábado estão em docs/rotina-de-estudo.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import consultas, db, importador, tempo  # noqa: E402

PASTAS = ("config", "dados/migracoes", "dados/backups", "indice",
          "conteudos", "planos", "sessoes", "simulados", "docs", "scripts", "tests")


def _ler_json(caminho: Path) -> dict:
    if not caminho.exists():
        return {}
    return json.loads(caminho.read_text(encoding="utf-8"))


class Ambiente:
    def __init__(self, args):
        self.raiz = Path(args.raiz).resolve() if args.raiz else db.RAIZ
        self.banco = Path(args.banco).resolve() if args.banco else self.raiz / "dados" / "estudos.sqlite"
        self.migracoes = self.raiz / "dados" / "migracoes"
        self.backups = self.raiz / "dados" / "backups"
        self.config = self.raiz / "config"
        self.perfil = _ler_json(self.config / "perfil.json")
        self.politicas = _ler_json(self.config / "politicas.json")
        self.tz = tempo.fuso(self.perfil.get("fuso_horario"))

    def contexto(self) -> importador.Contexto:
        fc = self.politicas.get("flashcards", {})
        return importador.Contexto(
            agora_iso=tempo.agora_iso(self.tz),
            escada=fc.get("escada_dias", [1, 3, 7, 14, 30, 60]),
            politica_id=fc.get("politica_id", "escada-v1"),
            politica_versao=self.politicas.get("versao", "desconhecida"),
            raiz=self.raiz,
            limiar_discursiva=float(self.politicas.get("discursivas", {}).get("limiar_acerto", 0.7)))

    @property
    def limite_novos(self) -> int:
        return int(self.politicas.get("flashcards", {}).get("limite_novos_por_dia") or 20)

    def carimbo(self) -> str:
        return tempo.agora(self.tz).strftime("%Y%m%d-%H%M%S")

    def conectar_migrado(self):
        if not self.banco.exists():
            raise SystemExit(f"Banco não encontrado em {self.banco}. Rode: python scripts/estudos.py iniciar")
        conn = db.conectar(self.banco)
        pend = db.migracoes_pendentes(conn, self.migracoes)
        if pend:
            conn.close()
            raise SystemExit(f"Há {len(pend)} migração(ões) pendente(s). Rode: python scripts/estudos.py iniciar")
        return conn


def cmd_iniciar(amb: Ambiente, args) -> int:
    criadas = []
    for p in PASTAS:
        d = amb.raiz / p
        if not d.exists():
            d.mkdir(parents=True)
            criadas.append(p)
    existia = amb.banco.exists()
    conn = db.conectar(amb.banco)
    try:
        pend = db.migracoes_pendentes(conn, amb.migracoes)
        if pend and existia and db.banco_tem_dados(conn):
            pasta = db.backup(conn, amb.backups, "antes-migracao", amb.carimbo(), amb.config)
            print(f"Backup antes da migração: {pasta}")
        aplicadas = db.migrar(conn, amb.migracoes, tempo.agora_iso(amb.tz))
    finally:
        conn.close()
    if criadas:
        print("Pastas criadas: " + ", ".join(criadas))
    print(("Banco criado" if not existia else "Banco existente") + f": {amb.banco}")
    if aplicadas:
        print("Migrações aplicadas: " + ", ".join(m.caminho.name for m in aplicadas))
    else:
        print("Nenhuma migração pendente.")
    return 0


def cmd_backup(amb: Ambiente, args) -> int:
    conn = amb.conectar_migrado()
    try:
        pasta = db.backup(conn, amb.backups, args.motivo, amb.carimbo(), amb.config)
    finally:
        conn.close()
    print(f"Backup criado: {pasta}")
    return 0


def cmd_importar(amb: Ambiente, args) -> int:
    conn = amb.conectar_migrado()
    codigo = 0
    try:
        for arq in args.arquivos:
            caminho = Path(arq)
            try:
                payload = json.loads(caminho.read_text(encoding="utf-8"))
                situacao = importador.situacao(conn, payload)
                if situacao == "nova" and db.banco_tem_dados(conn) and not args.sem_backup:
                    pasta = db.backup(conn, amb.backups, "antes-importacao", amb.carimbo(), amb.config)
                    print(f"Backup: {pasta}")
                rel = _relativo(caminho, amb.raiz)
                resumo = importador.importar(conn, payload, amb.contexto(), arquivo=rel)
            except importador.ErroValidacao as e:
                print(f"[REJEITADO] {arq}: nada foi gravado.")
                for linha in e.erros:
                    print(f"  - {linha}")
                codigo = 2
                continue
            except (importador.ConflitoImportacao, json.JSONDecodeError, OSError) as e:
                print(f"[REJEITADO] {arq}: {e}")
                codigo = 2
                continue
            if resumo.status == "ja_importado":
                print(f"[JÁ IMPORTADO] {arq} ({resumo.evento_id}); nada mudou.")
            else:
                cont = ", ".join(f"{k}={v}" for k, v in sorted(resumo.contagens.items()))
                print(f"[OK] {arq} ({resumo.tipo}, {resumo.evento_id}): {cont}")
    finally:
        conn.close()
    return codigo


def _relativo(caminho: Path, raiz: Path) -> str:
    try:
        return caminho.resolve().relative_to(raiz).as_posix()
    except ValueError:
        return str(caminho)


def cmd_revisar(amb: Ambiente, args) -> int:
    conn = amb.conectar_migrado()
    try:
        data = tempo.validar_data(args.data, "--data") if args.data else tempo.hoje(amb.tz)
        if args.cartao:
            if not args.avaliacao:
                raise SystemExit("Informe --avaliacao (errei, dificil, bom, facil).")
            evento = args.evento or f"rev-{uuid.uuid4()}"
            try:
                res = importador.registrar_revisao(
                    conn, amb.contexto(), evento, args.cartao, args.avaliacao,
                    args.data or tempo.agora_iso(amb.tz), args.origem)
            except (importador.ErroValidacao, importador.ConflitoImportacao) as e:
                print(f"[REJEITADO] {e}")
                return 2
            if res.get("repetida"):
                print(f"Revisão {evento} já estava registrada; nada mudou.")
            else:
                print(f"Revisão registrada ({evento}): estágio {res['estagio_antes'] or 'novo'} → "
                      f"{res['estagio_depois']}, próxima em {res['vence_em']} ({res['intervalo_dias']} dia(s)).")
            return 0
        venc, novos, exced = consultas.cartoes_devidos(conn, data, amb.limite_novos)
        print(f"Fila de {data.isoformat()}: {len(venc)} vencido(s), {len(novos)} novo(s)"
              + (f", {exced} novo(s) acima do limite diário de {amb.limite_novos}" if exced else ""))
        for r in [*venc, *novos]:
            marca = "novo" if r["novo"] else f"estágio {r['estagio']}, venceu {r['vence_em']}"
            print(f"- {r['cartao_id']} [{r['topico_id']}; {marca}]: {r['frente']}")
        if not venc and not novos:
            print("Nada para revisar.")
    finally:
        conn.close()
    return 0


def cmd_erro(amb: Ambiente, args) -> int:
    conn = amb.conectar_migrado()
    try:
        if not args.tentativa:
            pend = consultas.erros_sem_causa_confirmada(conn)
            print(f"Erros com causa não confirmada: {len(pend)}")
            for r in pend:
                exp = (r["explicacao"] or "")[:90]
                print(f"- {r['evento_id']} [{r['questao_id']}; {r['respondida_em'][:10]}; "
                      f"causa {r['causa'] or 'vazia'}]: {exp}")
            return 0
        if not args.causa:
            raise SystemExit("Informe --causa (" + ", ".join(importador.CAUSAS) + ").")
        try:
            res = importador.atualizar_causa_erro(conn, amb.contexto(), args.tentativa, args.causa,
                                                  not args.nao_confirmada, args.motivo)
        except importador.ErroValidacao as e:
            print(f"[REJEITADO] {e}")
            return 2
        a, d = res["antes"], res["depois"]
        if not res["alterado"]:
            print(f"Erro de {args.tentativa} já estava com causa {d['causa']}; nada mudou.")
        else:
            print(f"[OK] Erro de {args.tentativa}: causa {a['causa'] or 'vazia'} "
                  f"({'confirmada' if a['causa_confirmada'] else 'não confirmada'}) → {d['causa']} "
                  f"({'confirmada' if d['causa_confirmada'] else 'não confirmada'}). Registrado em alteracoes.")
    finally:
        conn.close()
    return 0


def cmd_diagnostico(amb: Ambiente, args) -> int:
    conn = amb.conectar_migrado()
    try:
        hoje = tempo.hoje(amb.tz)
        print(f"# Diagnóstico — gerado em {tempo.agora_iso(amb.tz)}\n")
        for linha in consultas.diagnostico(conn, amb.perfil, hoje, amb.limite_novos):
            print(linha)
    finally:
        conn.close()
    return 0


def montar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="estudos.py", description="Sistema pessoal de estudos (SQLite).")
    p.add_argument("--banco", help="caminho do banco (padrão: dados/estudos.sqlite)")
    p.add_argument("--raiz", help="raiz do projeto (padrão: pasta acima de scripts/)")
    sub = p.add_subparsers(dest="comando", required=True)

    sub.add_parser("iniciar", help="cria pastas e banco e aplica migrações, sem sobrescrever nada")

    b = sub.add_parser("backup", help="cópia consistente do banco e da configuração")
    b.add_argument("--motivo", default="manual")

    i = sub.add_parser("importar", help="valida e grava propostas JSON (catálogo, sessão)")
    i.add_argument("arquivos", nargs="+")
    i.add_argument("--sem-backup", action="store_true", help="não fazer backup antes de gravar")

    r = sub.add_parser("revisar", help="lista cartões devidos ou registra uma avaliação")
    r.add_argument("--data", help="AAAA-MM-DD (padrão: hoje no fuso do perfil)")
    r.add_argument("--cartao", help="ID do cartão a registrar")
    r.add_argument("--avaliacao", choices=["errei", "dificil", "bom", "facil"])
    r.add_argument("--origem", choices=["estudante", "tutor_inferida"], default="estudante")
    r.add_argument("--evento", help="ID do evento (reenvio com o mesmo ID não duplica)")

    e = sub.add_parser("erro", help="lista erros sem causa confirmada ou atualiza a causa de um erro")
    e.add_argument("--tentativa", help="evento_id da tentativa errada (ex.: t-s22-i1)")
    e.add_argument("--causa", choices=list(importador.CAUSAS))
    e.add_argument("--nao-confirmada", action="store_true",
                   help="grava a causa como hipótese, sem confirmação do estudante")
    e.add_argument("--motivo", help="texto gravado em alteracoes (padrão: gerado)")

    sub.add_parser("diagnostico", help="lacunas de configuração, banco, desempenho e revisões")
    return p


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = montar_parser().parse_args(argv)
    amb = Ambiente(args)
    comandos = {"iniciar": cmd_iniciar, "backup": cmd_backup, "importar": cmd_importar,
                "revisar": cmd_revisar, "erro": cmd_erro, "diagnostico": cmd_diagnostico}
    return comandos[args.comando](amb, args)


if __name__ == "__main__":
    raise SystemExit(main())
