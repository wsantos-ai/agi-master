-- Migração 0001: esquema inicial do banco de estudos.
-- Fonte oficial dos registros. Markdown/CSV são projeções.
-- Regras: tentativas e revisões nunca são apagadas; correções ficam em `alteracoes`.
-- Adaptado do sistema do abdi-concurso em 2026-12-11 para o mestrado em AGI:
--   * áreas = fases do currículo (CLAUDE.md); `questoes_edital` guarda o nº de semanas da fase;
--   * `topicos.item_edital` guarda a referência curricular (fontes [F-xx] / [B-xx]);
--   * tentativas de questões discursivas têm nota de rubrica (rubrica_nota / rubrica_maxima);
--   * causa de erro 'transferencia' = sabia o conceito, mas não aplicou em contexto novo.

-- ---------------------------------------------------------------- catálogo
CREATE TABLE areas (
    id              TEXT PRIMARY KEY,
    nome            TEXT NOT NULL,
    questoes_edital INTEGER CHECK (questoes_edital IS NULL OR questoes_edital >= 0),
    origem          TEXT NOT NULL,              -- ex.: curriculo_claude_md
    status          TEXT NOT NULL               -- ex.: confirmado
);

CREATE TABLE disciplinas (
    id     TEXT PRIMARY KEY,
    nome   TEXT NOT NULL,
    alerta TEXT
);

CREATE TABLE disciplina_areas (
    disciplina_id TEXT NOT NULL REFERENCES disciplinas(id),
    area_id       TEXT NOT NULL REFERENCES areas(id),
    PRIMARY KEY (disciplina_id, area_id)
);

-- Pastas/arquivos do acervo associados à disciplina (caminho relativo à raiz).
CREATE TABLE disciplina_acervo (
    disciplina_id TEXT NOT NULL REFERENCES disciplinas(id),
    caminho_rel   TEXT NOT NULL,
    PRIMARY KEY (disciplina_id, caminho_rel)
);

CREATE TABLE topicos (
    id            TEXT PRIMARY KEY,
    disciplina_id TEXT NOT NULL REFERENCES disciplinas(id),
    nome          TEXT NOT NULL,
    alerta        TEXT,
    item_edital   TEXT,
    origem        TEXT NOT NULL,
    status        TEXT NOT NULL,
    ativo         INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

CREATE TABLE topico_prerequisitos (
    topico_id       TEXT NOT NULL REFERENCES topicos(id),
    prerequisito_id TEXT NOT NULL REFERENCES topicos(id),
    PRIMARY KEY (topico_id, prerequisito_id),
    CHECK (topico_id <> prerequisito_id)
);

-- ---------------------------------------------------------------- fontes
CREATE TABLE fontes (
    id          TEXT PRIMARY KEY,               -- estável, derivado do caminho relativo
    caminho_rel TEXT NOT NULL UNIQUE,
    formato     TEXT NOT NULL,
    criado_em   TEXT NOT NULL
);

CREATE TABLE fonte_versoes (
    fonte_id         TEXT NOT NULL REFERENCES fontes(id),
    versao           INTEGER NOT NULL CHECK (versao >= 1),
    sha256           TEXT NOT NULL,
    tamanho_bytes    INTEGER,
    estado_extracao  TEXT NOT NULL CHECK (estado_extracao IN
                        ('pendente', 'extraido', 'sem_texto_ocr', 'nao_suportado', 'erro')),
    data_documento   TEXT,                      -- data/versão da norma ou material, quando conhecida
    versao_documento TEXT,
    processado_em    TEXT NOT NULL,
    observacao       TEXT,
    PRIMARY KEY (fonte_id, versao),
    UNIQUE (fonte_id, sha256)
);

CREATE TABLE trechos (
    id              INTEGER PRIMARY KEY,
    fonte_id        TEXT NOT NULL,
    fonte_versao    INTEGER NOT NULL,
    localizador     TEXT NOT NULL,              -- ex.: "p. 10", "linhas 23-27", "seção 2 §3"
    pagina_pdf      INTEGER,
    pagina_impressa TEXT,
    linha_ini       INTEGER,
    linha_fim       INTEGER,
    secao           TEXT,
    texto           TEXT,
    FOREIGN KEY (fonte_id, fonte_versao) REFERENCES fonte_versoes(fonte_id, versao),
    UNIQUE (fonte_id, fonte_versao, localizador)
);

CREATE TABLE topico_trechos (
    topico_id         TEXT NOT NULL REFERENCES topicos(id),
    trecho_id         INTEGER NOT NULL REFERENCES trechos(id),
    status_mapeamento TEXT NOT NULL CHECK (status_mapeamento IN ('confirmado', 'pendente_revisao')),
    PRIMARY KEY (topico_id, trecho_id)
);

-- ---------------------------------------------------------------- planos
CREATE TABLE planos (
    id                         TEXT PRIMARY KEY,
    versao                     TEXT NOT NULL,
    gerado_em                  TEXT NOT NULL,
    inicio                     TEXT NOT NULL,
    fim                        TEXT NOT NULL,
    arquivo_md                 TEXT,
    minutos_disponiveis_semana INTEGER,
    minutos_planejados_semana  INTEGER,
    perfil_versao              TEXT,
    politicas_versao           TEXT,
    status                     TEXT NOT NULL CHECK (status IN ('rascunho', 'vigente', 'substituido')),
    observacao                 TEXT,
    CHECK (minutos_planejados_semana IS NULL OR minutos_disponiveis_semana IS NULL
           OR minutos_planejados_semana <= minutos_disponiveis_semana)
);

CREATE TABLE blocos (
    id                  INTEGER PRIMARY KEY,
    plano_id            TEXT NOT NULL REFERENCES planos(id),
    data                TEXT NOT NULL,
    ordem               INTEGER NOT NULL DEFAULT 1,
    disciplina_id       TEXT REFERENCES disciplinas(id),
    topicos_json        TEXT,
    objetivo            TEXT NOT NULL,
    duracao_min         INTEGER NOT NULL CHECK (duracao_min > 0),
    material            TEXT,
    atividade           TEXT,
    criterio_conclusao  TEXT,
    estado              TEXT NOT NULL DEFAULT 'planejado' CHECK (estado IN
                            ('planejado', 'concluido', 'parcial', 'nao_realizado', 'reagendado')),
    estado_informado_em TEXT,
    UNIQUE (plano_id, data, ordem)
);

-- ---------------------------------------------------------------- sessões
CREATE TABLE sessoes (
    id              TEXT PRIMARY KEY,
    data            TEXT NOT NULL,
    tipo            TEXT NOT NULL CHECK (tipo IN
                        ('diagnostico', 'estudo', 'revisao', 'simulado', 'checkpoint')),
    titulo          TEXT NOT NULL,
    bloco_id        INTEGER REFERENCES blocos(id),
    plano_ref       TEXT,
    minutos_medidos INTEGER CHECK (minutos_medidos IS NULL OR minutos_medidos >= 0), -- NULL = desconhecido
    observacao      TEXT,
    registro_md     TEXT,
    criado_em       TEXT NOT NULL
);

-- ---------------------------------------------------------------- questões
-- origem: oficial  = prova identificada e verificável (fontes/provas/)
--         terceiros = questão de material do acervo; banca citada no material não verificada
--         gerada    = criada pelo tutor (IA); nunca atribuída a banca
CREATE TABLE questoes (
    id              TEXT PRIMARY KEY,
    origem          TEXT NOT NULL CHECK (origem IN ('oficial', 'terceiros', 'gerada')),
    banca_declarada TEXT,
    orgao           TEXT,
    cargo           TEXT,
    ano             INTEGER,
    criado_em       TEXT NOT NULL,
    CHECK (origem <> 'gerada' OR (banca_declarada IS NULL AND orgao IS NULL AND ano IS NULL))
);

CREATE TABLE questao_versoes (
    questao_id        TEXT NOT NULL REFERENCES questoes(id),
    versao            INTEGER NOT NULL CHECK (versao >= 1),
    topico_id         TEXT NOT NULL REFERENCES topicos(id),
    tipo              TEXT NOT NULL CHECK (tipo IN ('multipla_escolha', 'certo_errado', 'discursiva')),
    enunciado         TEXT NOT NULL,
    alternativas_json TEXT,
    resposta          TEXT NOT NULL,
    fonte_gabarito    TEXT NOT NULL CHECK (fonte_gabarito IN ('oficial', 'acervo', 'tutor')),
    justificativa     TEXT,
    dificuldade       TEXT CHECK (dificuldade IS NULL OR dificuldade IN ('facil', 'media', 'dificil')),
    status            TEXT NOT NULL CHECK (status IN ('rascunho', 'validada', 'suspensa', 'contestada')),
    motivo_versao     TEXT,
    criado_em         TEXT NOT NULL,
    PRIMARY KEY (questao_id, versao),
    CHECK (tipo <> 'multipla_escolha' OR alternativas_json IS NOT NULL),
    CHECK (tipo <> 'certo_errado' OR resposta IN ('C', 'E'))
);

CREATE TABLE questao_fontes (
    id            INTEGER PRIMARY KEY,
    questao_id    TEXT NOT NULL,
    versao        INTEGER NOT NULL,
    rotulo        TEXT NOT NULL CHECK (rotulo IN ('acervo', 'ext-oficial', 'ext-secundaria', 'modelo')),
    caminho_rel   TEXT,
    localizador   TEXT,
    url           TEXT,
    consultado_em TEXT,
    nota          TEXT,
    FOREIGN KEY (questao_id, versao) REFERENCES questao_versoes(questao_id, versao),
    CHECK (rotulo <> 'acervo' OR (caminho_rel IS NOT NULL AND localizador IS NOT NULL)),
    CHECK (rotulo NOT IN ('ext-oficial', 'ext-secundaria') OR url IS NOT NULL)
);

-- ---------------------------------------------------------------- simulados
CREATE TABLE simulados (
    id               TEXT PRIMARY KEY,
    sessao_id        TEXT REFERENCES sessoes(id),
    tipo             TEXT NOT NULL CHECK (tipo IN ('diagnostico', 'parcial', 'completo')),
    arquivo_prova    TEXT,
    arquivo_gabarito TEXT,
    regra_ref        TEXT,                       -- ex.: regras_prova_objetiva/edital_2023
    criado_em        TEXT NOT NULL,
    encerrado_em     TEXT
);

CREATE TABLE simulado_questoes (
    simulado_id TEXT NOT NULL REFERENCES simulados(id),
    ordem       INTEGER NOT NULL CHECK (ordem >= 1),
    questao_id  TEXT NOT NULL,
    versao      INTEGER NOT NULL,
    PRIMARY KEY (simulado_id, ordem),
    UNIQUE (simulado_id, questao_id),
    FOREIGN KEY (questao_id, versao) REFERENCES questao_versoes(questao_id, versao)
);

-- ---------------------------------------------------------------- tentativas
CREATE TABLE tentativas (
    id                 INTEGER PRIMARY KEY,
    evento_id          TEXT NOT NULL UNIQUE,     -- idempotência
    questao_id         TEXT NOT NULL,
    questao_versao     INTEGER NOT NULL,
    sessao_id          TEXT REFERENCES sessoes(id),
    simulado_id        TEXT REFERENCES simulados(id),
    respondida_em      TEXT NOT NULL,
    resposta           TEXT,                     -- NULL quando branco / não sei
    resultado          TEXT NOT NULL CHECK (resultado IN ('acerto', 'erro', 'nao_sei', 'branco')),
    confianca          TEXT CHECK (confianca IS NULL OR confianca IN ('alta', 'media', 'baixa')),
    ajuda              INTEGER NOT NULL DEFAULT 0 CHECK (ajuda IN (0, 1)),
    ajuda_descricao    TEXT,
    tempo_segundos     INTEGER CHECK (tempo_segundos IS NULL OR tempo_segundos >= 0), -- NULL = desconhecido
    tempo_origem       TEXT CHECK (tempo_origem IS NULL OR tempo_origem IN ('medido', 'informado')),
    primeira_tentativa INTEGER NOT NULL CHECK (primeira_tentativa IN (0, 1)),
    rubrica_nota       REAL,                     -- só discursivas: pontos obtidos na rubrica
    rubrica_maxima     REAL,                     -- só discursivas: pontos possíveis
    observacao         TEXT,
    registrado_em      TEXT NOT NULL,
    FOREIGN KEY (questao_id, questao_versao) REFERENCES questao_versoes(questao_id, versao),
    CHECK ((resposta IS NULL) = (resultado IN ('nao_sei', 'branco'))),
    CHECK ((tempo_segundos IS NULL) = (tempo_origem IS NULL)),
    CHECK ((rubrica_nota IS NULL) = (rubrica_maxima IS NULL)),
    CHECK (rubrica_maxima IS NULL OR (rubrica_maxima > 0 AND rubrica_nota >= 0 AND rubrica_nota <= rubrica_maxima))
);

CREATE INDEX idx_tentativas_questao ON tentativas(questao_id, respondida_em);

CREATE TRIGGER tentativas_sem_delete BEFORE DELETE ON tentativas
BEGIN
    SELECT RAISE(ABORT, 'tentativas não podem ser apagadas');
END;

CREATE TRIGGER tentativas_imutaveis
BEFORE UPDATE OF evento_id, questao_id, questao_versao, respondida_em, resposta, resultado,
                 ajuda, primeira_tentativa, rubrica_nota, rubrica_maxima ON tentativas
BEGIN
    SELECT RAISE(ABORT, 'tentativas são imutáveis; registre a correção em alteracoes');
END;

-- ---------------------------------------------------------------- caderno de erros
CREATE TABLE erros (
    id                        INTEGER PRIMARY KEY,
    tentativa_id              INTEGER NOT NULL UNIQUE REFERENCES tentativas(id),
    causa                     TEXT CHECK (causa IS NULL OR causa IN
                                  ('desconhecimento', 'confusao_conceitos', 'interpretacao',
                                   'calculo', 'gestao_tempo', 'desatencao', 'transferencia')),
    causa_confirmada          INTEGER NOT NULL DEFAULT 0 CHECK (causa_confirmada IN (0, 1)),
    explicacao                TEXT,
    fonte                     TEXT,
    acao_corretiva            TEXT,
    estado                    TEXT NOT NULL DEFAULT 'aberto' CHECK (estado IN ('aberto', 'revisado', 'superado')),
    superado_por_tentativa_id INTEGER REFERENCES tentativas(id),
    criado_em                 TEXT NOT NULL,
    atualizado_em             TEXT NOT NULL,
    CHECK (estado <> 'superado' OR superado_por_tentativa_id IS NOT NULL)
);

-- ---------------------------------------------------------------- flashcards
CREATE TABLE cartoes (
    id              TEXT PRIMARY KEY,
    topico_id       TEXT NOT NULL REFERENCES topicos(id),
    tipo            TEXT NOT NULL DEFAULT 'pergunta_resposta' CHECK (tipo IN ('pergunta_resposta', 'lacuna')),
    frente          TEXT NOT NULL,
    verso           TEXT NOT NULL,
    explicacao      TEXT,
    status          TEXT NOT NULL CHECK (status IN ('rascunho', 'ativo', 'suspenso')),
    sessao_origem_id TEXT REFERENCES sessoes(id),
    criado_em       TEXT NOT NULL,
    UNIQUE (topico_id, frente)
);

CREATE TABLE cartao_fontes (
    id            INTEGER PRIMARY KEY,
    cartao_id     TEXT NOT NULL REFERENCES cartoes(id),
    rotulo        TEXT NOT NULL CHECK (rotulo IN ('acervo', 'ext-oficial', 'ext-secundaria', 'modelo')),
    caminho_rel   TEXT,
    localizador   TEXT,
    url           TEXT,
    consultado_em TEXT,
    nota          TEXT,
    CHECK (rotulo <> 'acervo' OR (caminho_rel IS NOT NULL AND localizador IS NOT NULL)),
    CHECK (rotulo NOT IN ('ext-oficial', 'ext-secundaria') OR url IS NOT NULL)
);

CREATE TABLE revisoes (
    id               INTEGER PRIMARY KEY,
    evento_id        TEXT NOT NULL UNIQUE,
    cartao_id        TEXT NOT NULL REFERENCES cartoes(id),
    revisado_em      TEXT NOT NULL,
    data_revisao     TEXT NOT NULL,              -- AAAA-MM-DD no fuso do perfil
    avaliacao        TEXT NOT NULL CHECK (avaliacao IN ('errei', 'dificil', 'bom', 'facil')),
    avaliacao_origem TEXT NOT NULL CHECK (avaliacao_origem IN ('estudante', 'tutor_inferida')),
    estagio_antes    INTEGER,                    -- NULL = cartão nunca avaliado
    estagio_depois   INTEGER NOT NULL CHECK (estagio_depois >= 1),
    intervalo_dias   INTEGER NOT NULL CHECK (intervalo_dias >= 1),
    vence_em         TEXT NOT NULL,
    politica_id      TEXT NOT NULL,
    politica_versao  TEXT NOT NULL,
    sessao_id        TEXT REFERENCES sessoes(id),
    registrado_em    TEXT NOT NULL
);

CREATE INDEX idx_revisoes_cartao ON revisoes(cartao_id, data_revisao, id);

CREATE TRIGGER revisoes_sem_delete BEFORE DELETE ON revisoes
BEGIN
    SELECT RAISE(ABORT, 'revisões não podem ser apagadas');
END;

CREATE TRIGGER revisoes_imutaveis BEFORE UPDATE ON revisoes
BEGIN
    SELECT RAISE(ABORT, 'revisões são imutáveis');
END;

-- Estado atual de cada cartão = última revisão (ou nenhum).
CREATE VIEW v_agenda_cartoes AS
SELECT c.id AS cartao_id,
       c.topico_id,
       c.status,
       r.estagio_depois AS estagio,
       COALESCE(r.vence_em, substr(c.criado_em, 1, 10)) AS vence_em,
       r.data_revisao AS ultima_revisao,
       CASE WHEN r.id IS NULL THEN 1 ELSE 0 END AS novo
FROM cartoes c
LEFT JOIN revisoes r ON r.id = (
    SELECT r2.id FROM revisoes r2
    WHERE r2.cartao_id = c.id
    ORDER BY r2.data_revisao DESC, r2.revisado_em DESC, r2.id DESC
    LIMIT 1
);

-- ---------------------------------------------------------------- auditoria e importações
CREATE TABLE alteracoes (
    id          INTEGER PRIMARY KEY,
    tabela      TEXT NOT NULL,
    registro_id TEXT NOT NULL,
    antes_json  TEXT,
    depois_json TEXT,
    motivo      TEXT NOT NULL,
    alterado_em TEXT NOT NULL
);

CREATE TABLE importacoes (
    id           INTEGER PRIMARY KEY,
    evento_id    TEXT NOT NULL UNIQUE,
    tipo         TEXT NOT NULL,
    arquivo      TEXT,
    sha256       TEXT NOT NULL,
    importado_em TEXT NOT NULL,
    resumo_json  TEXT
);
