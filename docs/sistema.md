# Sistema de registro: CLI e formato de importação

> Adaptado do `abdi-concurso` em 2026-12-11. Python 3.10+ (testado com 3.12), só biblioteca padrão. O banco `dados/estudos.sqlite` é a fonte oficial dos registros; os Markdown de `sessoes/` e `simulados/` são projeções. O banco e os backups não são versionados (`.gitignore`).

## Comandos

Rode a partir da raiz do repositório. Opções globais: `--banco CAMINHO` e `--raiz PASTA` (para testes).

| Comando | O que faz |
| --- | --- |
| `python scripts/estudos.py iniciar` | Cria pastas que faltam e o banco, e aplica as migrações de `dados/migracoes/`. Não sobrescreve nada; faz backup antes de migrar banco com dados. |
| `python scripts/estudos.py importar ARQ.json [...]` | Valida e grava catálogo ou sessão. Tudo ou nada. Reimportar o mesmo arquivo não muda nada. Faz backup antes (`--sem-backup` desliga). |
| `python scripts/estudos.py revisar [--data AAAA-MM-DD]` | Lista os cartões devidos (vencidos + novos até o limite diário). |
| `python scripts/estudos.py revisar --cartao ID --avaliacao bom [--evento ID]` | Registra uma avaliação (`errei`, `dificil`, `bom`, `facil`) e mostra a próxima data. |
| `python scripts/estudos.py erro` | Lista erros com causa não confirmada. |
| `python scripts/estudos.py erro --tentativa EVENTO --causa X` | Atualiza a causa de um erro já gravado (rastreado em `alteracoes`). |
| `python scripts/estudos.py diagnostico` | Fase atual, catálogo, questões, desempenho por tópico, caderno de erros e fila de cartões. |
| `python scripts/estudos.py backup [--motivo TEXTO]` | Cópia consistente do banco e de `config/*.json` em `dados/backups/`. |

Recriar o banco do zero: `iniciar`, `importar conteudos/mapa-topicos.json` e depois os `sessoes/*.json` em ordem cronológica.

Testes: `python -m unittest discover -s tests` (dados sintéticos em pasta temporária; nunca tocam o banco real).

## Catálogo (`conteudos/mapa-topicos.json`)

`versao`, `origem`, `status`, `areas[]` (fases; `questoes_edital` = nº de semanas), `disciplinas[]` (`id`, `area`, `nome`, opcional `alerta` e `acervo`) e `topicos[]` (`id`, `disciplina`, `nome`, opcional `item_edital` = referência curricular com `[F-xx]`, `alerta`, `prerequisitos`, `ativo`). IDs nunca são apagados nem reaproveitados; tópico que sai do currículo fica `"ativo": false` com histórico.

## Sessão (`sessoes/*.json`)

JSON com `"tipo": "sessao"` e `evento_id` único.

- **`sessao`**: `id`, `data`, `tipo` (`diagnostico`, `estudo`, `revisao`, `simulado`, `checkpoint`), `titulo`, `plano_ref`, `minutos_medidos` (`null` = não medido), `observacao`, `registro_md`.
- **`questoes[]`**: `id`, `versao` (padrão 1), `origem` (`gerada` para tudo que o tutor cria), `topico`, `tipo`, `enunciado`, `resposta`, `fonte_gabarito` (`acervo` ou `tutor`), `justificativa`, `status` (`rascunho` ou `validada`), `fontes[]`.
  - `multipla_escolha`: `alternativas` (`{"A": ..., "E": ...}`), `resposta` = letra.
  - `certo_errado`: `resposta` = `C` ou `E`.
  - `discursiva`: `resposta` = resposta-modelo **e rubrica** (critérios e pontos).
- **`tentativas[]`**: `evento_id`, `questao`, `versao`, `respondida_em`, `resposta` (ou `null` com `nao_sei: true` / `branco: true`), `confianca` (`alta`, `media`, `baixa`), `ajuda`, `ajuda_descricao`, `tempo_segundos` + `tempo_origem` (juntos, ou ambos `null`), `observacao`.
  - **Discursiva respondida exige `rubrica: {"nota": x, "maxima": y}`.** O resultado é `acerto` quando `x / y >= discursivas.limiar_acerto` (`config/politicas.json`, hoje 0,7). Rubrica em questão objetiva é rejeitada.
- **`erros[]`**: `tentativa_evento`, `causa` (`desconhecimento`, `confusao_conceitos`, `interpretacao`, `calculo`, `gestao_tempo`, `desatencao`, `transferencia`), `causa_confirmada` (`true` só depois de confirmar com o estudante), `explicacao`, `fonte`, `acao_corretiva`.
- **`cartoes[]`**: `id`, `topico`, `frente`, `verso`, `explicacao`, `status` (`rascunho` ou `ativo`), `fontes[]`.
- **`revisoes[]`**: `evento_id`, `cartao`, `avaliacao`, `avaliacao_origem` (`estudante` ou `tutor_inferida`), `revisado_em`.
- **`fontes[]`**: `rotulo` (`acervo` exige `caminho` existente e `localizador`; `ext-oficial`/`ext-secundaria` exigem `url`; `modelo`), `consultado_em`, `nota` (comece com `[F-xx]` ou `[B-xx]`). Significado dos rótulos neste repositório: `docs/rotina-de-estudo.md`, seção 5.

### Validações bloqueantes

- Questão `validada` e cartão `ativo` precisam de fonte além de `modelo`.
- Tópicos das disciplinas `avaliacao` e `escala` (números de benchmark, leis de escala, emergência) precisam de fonte primária: `acervo` ou `ext-oficial`.
- Questão `gerada` não pode ter banca, órgão nem ano.
- Tentativas e revisões não podem ser apagadas nem alteradas; correção vira nova versão da questão ou registro em `alteracoes`.
- Tentativas da mesma questão são importadas em ordem cronológica.

### Exemplo mínimo de discursiva

```json
{
  "id": "q-g-s03-backprop-feynman-01", "versao": 1, "origem": "gerada",
  "topico": "f1-backpropagacao", "tipo": "discursiva",
  "enunciado": "Explique em 3 frases, sem a palavra 'derivada', por que backpropagation é eficiente.",
  "resposta": "Modelo: reaproveita resultados intermediários (regra da cadeia de trás para frente) ... Rubrica (3): mecanismo (1), exemplo próprio (1), limite declarado (1).",
  "fonte_gabarito": "tutor", "status": "rascunho",
  "fontes": [{"rotulo": "modelo", "nota": "[F-001] cap. 6 a conferir"}]
}
```

Tentativa correspondente: `{"evento_id": "t-s03-d1", "questao": "q-g-s03-backprop-feynman-01", "respondida_em": "2026-12-17T20:25:00-03:00", "resposta": "<texto do estudante>", "rubrica": {"nota": 2, "maxima": 3}, "confianca": "media"}`.
