"""Testes do banco, importador e agendador. Usam dados sintéticos em pasta temporária;
nunca tocam dados/estudos.sqlite."""
import io
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

RAIZ_REAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_REAL / "scripts"))

import estudos  # noqa: E402
from nucleo import agendador, consultas, db, importador  # noqa: E402

ESCADA = [1, 3, 7, 14, 30, 60]

CATALOGO = {
    "versao": "teste-1", "origem": "sintetico", "status": "teste",
    "areas": [{"id": "ar1", "nome": "Área sintética", "questoes_edital": 10}],
    "disciplinas": [{"id": "d1", "area": "ar1", "nome": "Disciplina sintética"},
                    {"id": "avaliacao", "area": ["ar1"], "nome": "Benchmarks sintéticos"}],
    "topicos": [{"id": "t1", "disciplina": "d1", "nome": "Tópico 1"},
                {"id": "t2", "disciplina": "d1", "nome": "Tópico 2", "prerequisitos": ["t1"]},
                {"id": "tbench", "disciplina": "avaliacao", "nome": "Benchmark sintético"}],
}


def sessao(evento="sess-teste-1", **extra):
    base = {
        "tipo": "sessao", "evento_id": evento,
        "sessao": {"id": "s-teste-1", "data": "2026-01-05", "tipo": "diagnostico", "titulo": "Sessão sintética"},
        "questoes": [
            {"id": "q1", "origem": "terceiros", "banca": "BANCA-X", "ano": 2020, "topico": "t1",
             "tipo": "multipla_escolha", "enunciado": "Pergunta 1?",
             "alternativas": {"A": "um", "B": "dois", "C": "três"}, "resposta": "B",
             "fonte_gabarito": "acervo", "status": "validada",
             "fontes": [{"rotulo": "acervo", "caminho": "acervo/q.txt", "localizador": "linha 1"}]},
            {"id": "q2", "origem": "gerada", "topico": "t1", "tipo": "certo_errado",
             "enunciado": "Afirmação 2.", "resposta": "Errado", "fonte_gabarito": "tutor",
             "status": "rascunho", "fontes": [{"rotulo": "modelo"}]},
        ],
        "tentativas": [
            {"evento_id": "t-a", "questao": "q1", "resposta": "b", "respondida_em": "2026-01-05", "confianca": "alta"},
            {"evento_id": "t-b", "questao": "q2", "resposta": None, "nao_sei": True, "respondida_em": "2026-01-05"},
        ],
        "erros": [{"tentativa_evento": "t-b", "causa": "desconhecimento", "causa_confirmada": True}],
        "cartoes": [
            {"id": "c1", "topico": "t1", "frente": "F1?", "verso": "V1", "status": "ativo",
             "fontes": [{"rotulo": "acervo", "caminho": "acervo/q.txt", "localizador": "linha 1"}]},
            {"id": "c2", "topico": "t1", "frente": "F2?", "verso": "V2", "status": "rascunho",
             "fontes": [{"rotulo": "modelo"}]},
        ],
    }
    base.update(extra)
    return base


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="estudos-teste-"))
        (self.tmp / "dados").mkdir()
        shutil.copytree(RAIZ_REAL / "dados" / "migracoes", self.tmp / "dados" / "migracoes")
        (self.tmp / "acervo").mkdir()
        (self.tmp / "acervo" / "q.txt").write_text("conteúdo sintético\n", encoding="utf-8")
        self.conn = db.conectar(self.tmp / "dados" / "estudos.sqlite")
        db.migrar(self.conn, self.tmp / "dados" / "migracoes", "2026-01-01T00:00:00-03:00")
        self.ctx = importador.Contexto("2026-01-05T10:00:00-03:00", ESCADA, "escada-v1", "teste", raiz=self.tmp)

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def contar(self, tabela):
        return self.conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]


class TestMigracoes(Base):
    def test_migrar_duas_vezes_nao_reaplica(self):
        self.assertEqual(db.migrar(self.conn, self.tmp / "dados" / "migracoes", "x"), [])

    def test_migracao_alterada_depois_de_aplicada_e_detectada(self):
        arq = next((self.tmp / "dados" / "migracoes").glob("0001_*.sql"))
        arq.write_text(arq.read_text(encoding="utf-8") + "\n-- editado\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            db.migracoes_pendentes(self.conn, self.tmp / "dados" / "migracoes")

    def test_chaves_estrangeiras_ativas(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO topicos (id, disciplina_id, nome, origem, status) "
                              "VALUES ('x', 'inexistente', 'X', 'o', 's')")


class TestCatalogo(Base):
    def test_importar_duas_vezes_nao_duplica(self):
        r1 = importador.importar(self.conn, CATALOGO, self.ctx)
        r2 = importador.importar(self.conn, CATALOGO, self.ctx)
        self.assertEqual(r1.status, "importado")
        self.assertEqual(r2.status, "ja_importado")
        self.assertEqual(self.contar("topicos"), 3)
        self.assertEqual(self.contar("topico_prerequisitos"), 1)

    def test_nova_versao_atualiza_e_registra_alteracao(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        novo = json.loads(json.dumps(CATALOGO))
        novo["versao"] = "teste-2"
        novo["topicos"][0]["nome"] = "Tópico 1 renomeado"
        importador.importar(self.conn, novo, self.ctx)
        self.assertEqual(self.contar("topicos"), 3)
        self.assertEqual(self.conn.execute("SELECT nome FROM topicos WHERE id='t1'").fetchone()[0],
                         "Tópico 1 renomeado")
        self.assertEqual(self.contar("alteracoes"), 1)

    def test_mesmo_evento_com_conteudo_diferente_e_conflito(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        alterado = json.loads(json.dumps(CATALOGO))
        alterado["topicos"][0]["nome"] = "outro"
        with self.assertRaises(importador.ConflitoImportacao):
            importador.importar(self.conn, alterado, self.ctx)


    def test_topico_pode_sobrescrever_origem_status_e_ficar_inativo(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        novo = json.loads(json.dumps(CATALOGO))
        novo["versao"] = "teste-2"
        novo["origem"], novo["status"] = "edital_novo", "confirmado"
        novo["areas"][0].update(origem="sintetico", status="teste")
        novo["topicos"][1].update(ativo=False, origem="sintetico", status="fora_do_edital")
        importador.importar(self.conn, novo, self.ctx)
        t1 = self.conn.execute("SELECT origem, status, ativo FROM topicos WHERE id='t1'").fetchone()
        t2 = self.conn.execute("SELECT origem, status, ativo FROM topicos WHERE id='t2'").fetchone()
        ar = self.conn.execute("SELECT origem, status FROM areas WHERE id='ar1'").fetchone()
        self.assertEqual(tuple(t1), ("edital_novo", "confirmado", 1))
        self.assertEqual(tuple(t2), ("sintetico", "fora_do_edital", 0))
        self.assertEqual(tuple(ar), ("sintetico", "teste"))

    def test_ativo_invalido_e_rejeitado(self):
        ruim = json.loads(json.dumps(CATALOGO))
        ruim["topicos"][0]["ativo"] = "nao"
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, ruim, self.ctx)
        self.assertEqual(self.contar("topicos"), 0)


class TestSessao(Base):
    def setUp(self):
        super().setUp()
        importador.importar(self.conn, CATALOGO, self.ctx)

    def test_importa_e_calcula_resultado(self):
        importador.importar(self.conn, sessao(), self.ctx)
        res = dict(self.conn.execute("SELECT evento_id, resultado FROM tentativas").fetchall())
        self.assertEqual(res, {"t-a": "acerto", "t-b": "nao_sei"})
        self.assertEqual(self.contar("erros"), 1)
        self.assertEqual(self.conn.execute("SELECT resposta FROM questao_versoes WHERE questao_id='q2'")
                         .fetchone()[0], "E")

    def test_reimportar_nao_duplica(self):
        importador.importar(self.conn, sessao(), self.ctx)
        r = importador.importar(self.conn, sessao(), self.ctx)
        self.assertEqual(r.status, "ja_importado")
        self.assertEqual(self.contar("tentativas"), 2)

    def test_reenvio_de_evento_de_tentativa_em_outro_arquivo_nao_duplica(self):
        importador.importar(self.conn, sessao(), self.ctx)
        p = sessao("sess-teste-2")
        p["erros"] = []
        importador.importar(self.conn, p, self.ctx)
        self.assertEqual(self.contar("tentativas"), 2)

    def test_primeira_tentativa_e_repeticao(self):
        importador.importar(self.conn, sessao(), self.ctx)
        p = {"tipo": "sessao", "evento_id": "sess-teste-3",
             "sessao": {"id": "s-teste-3", "data": "2026-01-06", "tipo": "revisao", "titulo": "Repetição"},
             "tentativas": [{"evento_id": "t-c", "questao": "q1", "resposta": "A", "respondida_em": "2026-01-06"}]}
        importador.importar(self.conn, p, self.ctx)
        rows = dict(self.conn.execute("SELECT evento_id, primeira_tentativa FROM tentativas").fetchall())
        self.assertEqual(rows["t-a"], 1)
        self.assertEqual(rows["t-c"], 0)

    def test_tentativa_fora_de_ordem_cronologica_e_rejeitada(self):
        importador.importar(self.conn, sessao(), self.ctx)
        p = {"tipo": "sessao", "evento_id": "sess-antiga",
             "sessao": {"id": "s-antiga", "data": "2026-01-01", "tipo": "estudo", "titulo": "Antiga"},
             "tentativas": [{"evento_id": "t-z", "questao": "q1", "resposta": "A", "respondida_em": "2026-01-01"}]}
        with self.assertRaises(importador.ConflitoImportacao):
            importador.importar(self.conn, p, self.ctx)
        self.assertEqual(self.contar("tentativas"), 2)  # transação desfeita

    def test_tentativas_nao_podem_ser_apagadas_nem_alteradas(self):
        importador.importar(self.conn, sessao(), self.ctx)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM tentativas")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE tentativas SET resultado = 'acerto'")

    def test_questao_gerada_nao_pode_ter_banca(self):
        p = sessao()
        p["questoes"][1]["banca"] = "BANCA-X"
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)
        self.assertEqual(self.contar("sessoes"), 0)

    def test_cartao_so_com_modelo_nao_pode_ser_ativo(self):
        p = sessao()
        p["cartoes"][1]["status"] = "ativo"
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)

    def test_cartao_rascunho_promovido_a_ativo_com_fonte_verificavel(self):
        importador.importar(self.conn, sessao(), self.ctx)
        fonte_ok = {"rotulo": "ext-secundaria", "url": "https://exemplo.test/f2"}
        p = sessao(evento="sess-teste-2",
                   sessao={"id": "s-teste-2", "data": "2026-01-06", "tipo": "revisao", "titulo": "Curadoria"},
                   questoes=[], tentativas=[], erros=[],
                   cartoes=[{"id": "c2", "topico": "t1", "frente": "F2?", "verso": "V2 corrigido",
                             "status": "ativo", "fontes": [{"rotulo": "modelo"}, fonte_ok]}])
        r = importador.importar(self.conn, p, self.ctx)
        self.assertEqual(r.contagens.get("cartoes_promovidos"), 1)
        row = self.conn.execute("SELECT status, verso FROM cartoes WHERE id = 'c2'").fetchone()
        self.assertEqual((row["status"], row["verso"]), ("ativo", "V2 corrigido"))
        rotulos = sorted(f[0] for f in self.conn.execute(
            "SELECT rotulo FROM cartao_fontes WHERE cartao_id = 'c2'"))
        self.assertEqual(rotulos, ["ext-secundaria", "modelo"])   # a fonte 'modelo' não duplica
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) FROM alteracoes WHERE tabela = 'cartoes' AND registro_id = 'c2'").fetchone()[0], 1)
        # reimportar o mesmo arquivo não faz nada
        self.assertEqual(importador.importar(self.conn, p, self.ctx).status, "ja_importado")

    def test_promocao_sem_fonte_verificavel_e_rejeitada(self):
        importador.importar(self.conn, sessao(), self.ctx)
        p = sessao(evento="sess-teste-2",
                   sessao={"id": "s-teste-2", "data": "2026-01-06", "tipo": "revisao", "titulo": "Curadoria"},
                   questoes=[], tentativas=[], erros=[],
                   cartoes=[{"id": "c2", "topico": "t1", "frente": "F2?", "verso": "V2",
                             "status": "ativo", "fontes": [{"rotulo": "modelo"}]}])
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)
        self.assertEqual(self.conn.execute("SELECT status FROM cartoes WHERE id = 'c2'").fetchone()[0], "rascunho")

    def test_promocao_nao_pode_mudar_a_frente(self):
        importador.importar(self.conn, sessao(), self.ctx)
        p = sessao(evento="sess-teste-2",
                   sessao={"id": "s-teste-2", "data": "2026-01-06", "tipo": "revisao", "titulo": "Curadoria"},
                   questoes=[], tentativas=[], erros=[],
                   cartoes=[{"id": "c2", "topico": "t1", "frente": "Outra frente?", "verso": "V2",
                             "status": "ativo", "fontes": [{"rotulo": "ext-secundaria", "url": "https://exemplo.test/f2"}]}])
        with self.assertRaises(importador.ConflitoImportacao):
            importador.importar(self.conn, p, self.ctx)

    def test_cartao_ativo_nao_volta_a_rascunho_pelo_importador(self):
        importador.importar(self.conn, sessao(), self.ctx)
        p = sessao(evento="sess-teste-2",
                   sessao={"id": "s-teste-2", "data": "2026-01-06", "tipo": "revisao", "titulo": "Curadoria"},
                   questoes=[], tentativas=[], erros=[],
                   cartoes=[{"id": "c1", "topico": "t1", "frente": "F1?", "verso": "V1", "status": "rascunho",
                             "fontes": [{"rotulo": "modelo"}]}])
        with self.assertRaises(importador.ConflitoImportacao):
            importador.importar(self.conn, p, self.ctx)

    def test_resultado_experimental_exige_fonte_primaria(self):
        p = sessao()
        p["cartoes"].append({"id": "c3", "topico": "tbench", "frente": "Score?", "verso": "x",
                             "status": "ativo",
                             "fontes": [{"rotulo": "ext-secundaria", "url": "https://exemplo.invalid"}]})
        with self.assertRaises(importador.ErroValidacao) as cm:
            importador.importar(self.conn, p, self.ctx)
        self.assertIn("fonte primária", str(cm.exception))

    def _discursiva(self, **tentativa):
        t = {"evento_id": "t-d", "questao": "qd", "respondida_em": "2026-01-05"}
        t.update(tentativa)
        return sessao(questoes=[{"id": "qd", "origem": "gerada", "topico": "t1", "tipo": "discursiva",
                                 "enunciado": "Critique a arquitetura.", "resposta": "Rubrica: 3 critérios.",
                                 "fonte_gabarito": "tutor", "status": "rascunho",
                                 "fontes": [{"rotulo": "modelo"}]}],
                      tentativas=[t], erros=[], cartoes=[])

    def test_discursiva_usa_rubrica_e_limiar(self):
        importador.importar(self.conn, self._discursiva(resposta="texto livre", rubrica={"nota": 2, "maxima": 3}),
                            self.ctx)
        row = self.conn.execute("SELECT resposta, resultado, rubrica_nota, rubrica_maxima FROM tentativas").fetchone()
        self.assertEqual(tuple(row), ("texto livre", "erro", 2.0, 3.0))   # 2/3 < 0,7

    def test_discursiva_acima_do_limiar_e_acerto(self):
        importador.importar(self.conn, self._discursiva(resposta="texto", rubrica={"nota": 3, "maxima": 3}),
                            self.ctx)
        self.assertEqual(self.conn.execute("SELECT resultado FROM tentativas").fetchone()[0], "acerto")

    def test_discursiva_sem_rubrica_e_rejeitada(self):
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, self._discursiva(resposta="texto"), self.ctx)
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, self._discursiva(resposta="t", rubrica={"nota": 4, "maxima": 3}),
                                self.ctx)
        self.assertEqual(self.contar("tentativas"), 0)

    def test_rubrica_em_objetiva_e_rejeitada(self):
        p = sessao()
        p["tentativas"][0]["rubrica"] = {"nota": 1, "maxima": 1}
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)

    def test_causa_transferencia_aceita(self):
        p = sessao()
        p["erros"][0]["causa"] = "transferencia"
        importador.importar(self.conn, p, self.ctx)
        self.assertEqual(self.conn.execute("SELECT causa FROM erros").fetchone()[0], "transferencia")

    def test_gabarito_do_tutor_em_questao_de_terceiros_nao_valida(self):
        p = sessao()
        p["questoes"][0]["fonte_gabarito"] = "tutor"
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)

    def test_fonte_do_acervo_inexistente_e_rejeitada(self):
        p = sessao()
        p["questoes"][0]["fontes"][0]["caminho"] = "acervo/nao-existe.txt"
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)

    def test_erro_em_tentativa_correta_e_rejeitado(self):
        p = sessao()
        p["erros"] = [{"tentativa_evento": "t-a", "causa": "desatencao"}]
        with self.assertRaises(importador.ErroValidacao):
            importador.importar(self.conn, p, self.ctx)
        self.assertEqual(self.contar("tentativas"), 0)

    def test_tempo_nao_medido_fica_desconhecido(self):
        importador.importar(self.conn, sessao(), self.ctx)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM tentativas WHERE tempo_segundos IS NULL")
                         .fetchone()[0], 2)


class TestAgendador(unittest.TestCase):
    D = date(2026, 1, 10)

    def r(self, estagio, aval):
        res = agendador.proxima_revisao(estagio, aval, ESCADA, self.D)
        return res.estagio, res.intervalo_dias

    def test_primeira_avaliacao(self):
        self.assertEqual(self.r(None, "bom"), (1, 1))
        self.assertEqual(self.r(None, "facil"), (2, 3))
        self.assertEqual(self.r(None, "errei"), (1, 1))
        self.assertEqual(self.r(None, "dificil"), (1, 1))

    def test_transicoes(self):
        self.assertEqual(self.r(2, "bom"), (3, 7))
        self.assertEqual(self.r(2, "facil"), (4, 14))
        self.assertEqual(self.r(3, "dificil"), (3, 4))   # ceil(7/2)
        self.assertEqual(self.r(5, "errei"), (1, 1))

    def test_ultimo_estagio_mantem_maximo(self):
        self.assertEqual(self.r(6, "bom"), (6, 60))
        self.assertEqual(self.r(5, "facil"), (6, 60))

    def test_data_conta_da_revisao_efetiva(self):
        res = agendador.proxima_revisao(2, "bom", ESCADA, date(2026, 3, 1))
        self.assertEqual(res.vence_em, date(2026, 3, 8))

    def test_avaliacao_invalida(self):
        with self.assertRaises(ValueError):
            agendador.proxima_revisao(1, "otimo", ESCADA, self.D)


class TestRevisoes(Base):
    def setUp(self):
        super().setUp()
        importador.importar(self.conn, CATALOGO, self.ctx)
        importador.importar(self.conn, sessao(), self.ctx)

    def test_revisao_altera_data_e_mantem_evento_anterior(self):
        importador.registrar_revisao(self.conn, self.ctx, "r1", "c1", "bom", "2026-01-05")
        res = importador.registrar_revisao(self.conn, self.ctx, "r2", "c1", "bom", "2026-01-07")
        self.assertEqual((res["estagio_antes"], res["estagio_depois"], res["vence_em"]), (1, 2, "2026-01-10"))
        self.assertEqual(self.contar("revisoes"), 2)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM revisoes")

    def test_reenvio_do_mesmo_evento_nao_duplica(self):
        importador.registrar_revisao(self.conn, self.ctx, "r1", "c1", "bom", "2026-01-05")
        res = importador.registrar_revisao(self.conn, self.ctx, "r1", "c1", "bom", "2026-01-05")
        self.assertTrue(res["repetida"])
        self.assertEqual(self.contar("revisoes"), 1)

    def test_rascunho_nao_entra_na_fila_nem_pode_ser_revisado(self):
        venc, novos, _ = consultas.cartoes_devidos(self.conn, date(2026, 1, 5), 20)
        self.assertEqual([r["cartao_id"] for r in novos], ["c1"])
        with self.assertRaises(importador.ErroValidacao):
            importador.registrar_revisao(self.conn, self.ctx, "r9", "c2", "bom", "2026-01-05")

    def test_fila_respeita_vencimento_e_limite_de_novos(self):
        importador.registrar_revisao(self.conn, self.ctx, "r1", "c1", "facil", "2026-01-05")  # vence 08/01
        venc, novos, _ = consultas.cartoes_devidos(self.conn, date(2026, 1, 7), 20)
        self.assertEqual(venc, [])
        venc, _, _ = consultas.cartoes_devidos(self.conn, date(2026, 1, 8), 20)
        self.assertEqual([r["cartao_id"] for r in venc], ["c1"])
        _, novos, exced = consultas.cartoes_devidos(self.conn, date(2026, 1, 5), 0)
        self.assertEqual(novos, [])


    def test_cartao_de_topico_inativo_sai_da_fila_sem_apagar_historico(self):
        importador.registrar_revisao(self.conn, self.ctx, "r1", "c1", "bom", "2026-01-05")  # vence 06/01
        inativo = json.loads(json.dumps(CATALOGO))
        inativo["versao"] = "teste-2"
        inativo["topicos"][0]["ativo"] = False
        importador.importar(self.conn, inativo, self.ctx)
        venc, novos, _ = consultas.cartoes_devidos(self.conn, date(2026, 1, 6), 20)
        self.assertEqual((venc, novos), ([], []))
        self.assertEqual(self.contar("revisoes"), 1)


class TestMetricas(Base):
    def test_divisao_por_zero_vira_sem_dados(self):
        self.assertEqual(consultas.taxa(0, 0), "sem dados")
        self.assertEqual(consultas.taxa(1, 4), "1/4 (25%)")

    def test_sem_tentativas_e_nao_avaliado(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        texto = "\n".join(consultas.diagnostico(self.conn, {}, date(2026, 1, 5), 20))
        self.assertIn("não avaliado", texto)

    def test_desempenho_separa_origem(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        importador.importar(self.conn, sessao(), self.ctx)
        linhas = {(r["topico"], r["origem"]): r for r in consultas.desempenho_por_topico(self.conn)}
        self.assertEqual(linhas[("t1", "terceiros")]["primeiras_acerto_indep"], 1)
        self.assertEqual(linhas[("t1", "gerada")]["sem_resposta"], 1)


class TestCausaErro(Base):
    def setUp(self):
        super().setUp()
        importador.importar(self.conn, CATALOGO, self.ctx)
        p = sessao()
        p["erros"] = [{"tentativa_evento": "t-b", "causa": None, "causa_confirmada": False}]
        importador.importar(self.conn, p, self.ctx)

    def causa(self):
        return tuple(self.conn.execute("SELECT causa, causa_confirmada FROM erros").fetchone())

    def test_atualiza_e_registra_alteracao(self):
        self.assertEqual(len(consultas.erros_sem_causa_confirmada(self.conn)), 1)
        res = importador.atualizar_causa_erro(self.conn, self.ctx, "t-b", "confusao_conceitos")
        self.assertTrue(res["alterado"])
        self.assertEqual(self.causa(), ("confusao_conceitos", 1))
        alt = self.conn.execute("SELECT tabela, antes_json, depois_json FROM alteracoes "
                                "WHERE tabela='erros'").fetchall()
        self.assertEqual(len(alt), 1)
        self.assertEqual(json.loads(alt[0]["antes_json"]), {"causa": None, "causa_confirmada": 0})
        self.assertEqual(consultas.erros_sem_causa_confirmada(self.conn), [])

    def test_repetir_nao_duplica_alteracao(self):
        importador.atualizar_causa_erro(self.conn, self.ctx, "t-b", "calculo")
        res = importador.atualizar_causa_erro(self.conn, self.ctx, "t-b", "calculo")
        self.assertFalse(res["alterado"])
        self.assertEqual(self.contar("alteracoes WHERE tabela='erros'"), 1)

    def test_nao_confirmada(self):
        importador.atualizar_causa_erro(self.conn, self.ctx, "t-b", "desatencao", confirmada=False)
        self.assertEqual(self.causa(), ("desatencao", 0))

    def test_rejeita_causa_invalida_e_tentativa_sem_erro(self):
        with self.assertRaises(importador.ErroValidacao):
            importador.atualizar_causa_erro(self.conn, self.ctx, "t-b", "preguica")
        with self.assertRaises(importador.ErroValidacao):
            importador.atualizar_causa_erro(self.conn, self.ctx, "t-a", "calculo")
        with self.assertRaises(importador.ErroValidacao):
            importador.atualizar_causa_erro(self.conn, self.ctx, "t-inexistente", "calculo")
        self.assertEqual(self.causa(), (None, 0))


class TestCLI(Base):
    def rodar(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            cod = estudos.main(["--raiz", str(self.tmp), *args])
        return cod, buf.getvalue()

    def test_fluxo_iniciar_importar_backup(self):
        self.conn.close()
        (self.tmp / "dados" / "estudos.sqlite").unlink()
        cod, out = self.rodar("iniciar")
        self.assertEqual(cod, 0)
        self.assertIn("0001_inicial.sql", out)
        cat = self.tmp / "cat.json"
        cat.write_text(json.dumps(CATALOGO), encoding="utf-8")
        self.assertEqual(self.rodar("importar", str(cat))[0], 0)
        cod, out = self.rodar("importar", str(cat))
        self.assertIn("JÁ IMPORTADO", out)
        self.assertEqual(self.rodar("backup", "--motivo", "teste")[0], 0)
        self.assertTrue(any((self.tmp / "dados" / "backups").glob("*_teste/estudos.sqlite")))
        cod, out = self.rodar("diagnostico")
        self.assertEqual(cod, 0)
        self.conn = db.conectar(self.tmp / "dados" / "estudos.sqlite")

    def test_erro_lista_e_atualiza(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        p = sessao()
        p["erros"] = [{"tentativa_evento": "t-b", "causa": None}]
        importador.importar(self.conn, p, self.ctx)
        cod, out = self.rodar("erro")
        self.assertEqual(cod, 0)
        self.assertIn("t-b", out)
        cod, out = self.rodar("erro", "--tentativa", "t-b", "--causa", "interpretacao")
        self.assertEqual(cod, 0)
        self.assertIn("[OK]", out)
        cod, out = self.rodar("erro", "--tentativa", "t-x", "--causa", "interpretacao")
        self.assertEqual(cod, 2)

    def test_importacao_invalida_nao_grava(self):
        importador.importar(self.conn, CATALOGO, self.ctx)
        p = sessao()
        p["questoes"][1]["banca"] = "X"
        arq = self.tmp / "s.json"
        arq.write_text(json.dumps(p), encoding="utf-8")
        cod, out = self.rodar("importar", "--sem-backup", str(arq))
        self.assertEqual(cod, 2)
        self.assertIn("REJEITADO", out)
        self.assertEqual(self.contar("sessoes"), 0)


if __name__ == "__main__":
    unittest.main()
