# Rotina de estudo: sessão diária e simulado semanal

> Adaptada do sistema do projeto `abdi-concurso` em 2026-12-11. Vale a partir de 2026-12-14.
> Disponibilidade: `config/perfil.json` (30 min de seg a sex, sábado com simulado). Plano vigente: `planos/plano-mestrado-v1.md`.

O concurso ensinou três coisas que valem aqui: **estudar todo dia um pouco** vence estudar muito de vez em quando; **testar antes e depois** de estudar mede o que você aprendeu (e não o que leu); e **registrar o erro com a causa** transforma tropeço em plano. O mestrado acrescenta o que o concurso não tinha: a aula em cinco partes (CLAUDE.md), o Teste Feynman e o Mapa da ignorância.

A diferença de fundo: no concurso, a régua é o gabarito da banca. Aqui não há banca. A régua é o **critério de passagem de cada fase** (CLAUDE.md) e a pergunta "consigo explicar, aplicar em contexto novo e dizer quando falha?". Por isso o simulado tem questões discursivas, corrigidas por rubrica.

---

## 1. Sessão de tópico (seg a qui, 30 min)

O estudante abre a sessão escrevendo "bora" (ou o nome do tópico). O tutor lê `config/perfil.json`, a semana no plano vigente e roda `python scripts/estudos.py revisar` e `diagnostico`.

| Min | Etapa | O que acontece | Parte da aula (CLAUDE.md) |
| --- | --- | --- | --- |
| 0-4 | **Recordação** | Até 3 cartões vencidos ou 1 pergunta da sessão anterior. Sem consulta. O estudante avalia: errei, difícil, bom, fácil. | — |
| 4-7 | **Pré-teste** | 2 questões objetivas do tópico do dia, **antes** de estudar. Errar é esperado; o pré-teste mostra o que o estudo precisa cobrir. | 1. Abertura (o problema que o conceito resolve) |
| 7-20 | **Aula** | Explicação precisa, intuição, 1 exemplo e 1 contraexemplo, sempre ancorados em trecho de fonte `[F-xx]`/`[B-xx]` com localizador. Analogia só com limite declarado. | 2. Explicação + 3. Exemplos |
| 20-26 | **Fechamento** | 2 objetivas + 1 discursiva curta. A discursiva é sempre um dos testes Feynman: "explique em 3 frases sem jargão", "invente um 3º exemplo em outro contexto" ou "diga quando isso falha". | 4. Exercícios |
| 26-30 | **Registro** | Causa de cada erro confirmada com o estudante. Até 3 cartões novos. Lacuna real vira pergunta no `MAPA-DA-IGNORANCIA.md`. Takeaway em uma frase. | 5. Resumo que fica |

**Regras da sessão**
- Tentativa real antes de qualquer resposta. Dica dada = acerto assistido (`ajuda: true`), nunca acerto independente.
- Confiança em cada resposta: marque `?` quando for chute ou dúvida.
- Tópico grande ocupa 2 ou 3 sessões (o plano diz quantas). A 1ª sessão faz a aula e gera o rascunho da nota em `notas/`; a última aplica o Teste Feynman e marca a nota como pronta (ou não) no `NOTAS-INDEX.md`.
- Passou de 30 min? Pare no fim da etapa em curso e registre o que faltou como pendência. Atraso **não acumula**: a próxima sessão continua do ponto, e o plano é reordenado na sexta.
- Sessão não feita é registrada como não realizada no plano, sem culpa e sem "sessão dupla" no dia seguinte.

## 2. Consolidação semanal (sexta, 30 min)

| Min | Etapa |
| --- | --- |
| 0-12 | Fila de revisão de cartões (`revisar`), incluindo os que venceram na semana. |
| 12-22 | Refazer, sem consulta, as questões erradas da semana (o caderno de erros). Acerto agora não é "superado": só conta como superado quando acertar de novo num simulado ou numa sessão seguinte, sem ajuda. |
| 22-30 | Atualizar `NOTAS-INDEX.md` e o Mapa da ignorância; revisar a grade da semana seguinte no plano (reordenar atrasos dentro da capacidade). |

Feriado na sexta (25/12, 01/01, Sexta-feira Santa): a consolidação não acontece e nada é empurrado para o sábado. A fila de cartões espera.

## 3. Simulado semanal (sábado, 60 + 30 min)

**Antes (tutor):** gera `simulados/AAAA-MM-DD-simulado-NN.md` (caderno) e `simulados/AAAA-MM-DD-simulado-NN-gabarito.md` (gabarito comentado, com a rubrica de cada discursiva). O estudante **não abre** o gabarito.

**Composição** (regra em `config/perfil.json` → `regra_simulado`):
- 16 questões: 10 de múltipla escolha (5 alternativas), 4 de certo/errado, 2 discursivas (0 a 3 pontos cada). Total: 20 pontos.
- 60% do conteúdo da semana, 25% de revisão intercalada (semanas anteriores, com prioridade para o caderno de erros) e 15% de **transferência**: o conceito aplicado a um problema que nenhuma sessão mostrou.
- No último sábado de cada fase, uma das discursivas é o **critério de passagem** da fase.
- Toda questão tem origem `gerada` (criada pelo tutor). Questão sobre número de benchmark, escala ou data só sai de rascunho com fonte primária.

**Aplicação:** o estudante escreve "começar"; o tutor anota a hora. Preenche `Resposta:` no caderno (letra, C/E ou texto), com `?` quando tiver dúvida. Sem consulta, sem ajuda. Ao final, escreve "entreguei"; o tutor anota a hora (tempo medido).

**Correção (30 min):**
1. Objetivas pelo gabarito; discursivas pela rubrica, com a nota mostrada critério a critério.
2. Causa de cada erro, **confirmada com o estudante**: `desconhecimento`, `confusao_conceitos`, `interpretacao`, `calculo`, `gestao_tempo`, `desatencao` ou `transferencia` (sabia o conceito, não aplicou no contexto novo).
3. Erro que revela lacuna real → pergunta no Mapa da ignorância (não reescrever a questão até ficar fácil).
4. Cartões para os erros (dentro do limite diário).
5. Tabela de evolução: acertos por tipo, pontos, taxa de acerto com e sem `?`, por fase.

Não há nota de corte nem previsão de "aprovação". Comparação entre simulados é aproximada, porque os cadernos são diferentes.

## 4. Registro (toda sessão e todo simulado)

Ao final, o tutor gera dois arquivos com o mesmo nome em `sessoes/`:
- `AAAA-MM-DD-sNN-<tema>.md` (sessão de tópico), `AAAA-MM-DD-cNN-consolidacao.md` (sexta) ou `AAAA-MM-DD-simNN-simulado-NN.md` (sábado): o relato legível.
- o `.json` de importação (formato em `docs/sistema.md`).

Depois roda `python scripts/estudos.py importar sessoes/<arquivo>.json`. **Só diga que o progresso foi salvo depois de o importador responder `[OK]`.**

O que vai para cada lugar:

| Evento | Banco (`dados/estudos.sqlite`) | Arquivos do mestrado |
| --- | --- | --- |
| Questão respondida | `tentativas` (imutável) | — |
| Erro | `erros`, com causa | Mapa da ignorância, se for lacuna real |
| Conceito a reter | `cartoes` (ativo só com fonte além de `modelo`) | — |
| Aula dada | `sessoes` | rascunho ou atualização em `notas/` |
| Fonte nova usada | `fontes[]` da questão/cartão (`nota` começa com `[F-xx]`) | `FONTES.md` (antes de usar) |
| Nota passou no Teste Feynman | — | `NOTAS-INDEX.md` → `pronto` |

## 5. Rótulos de fonte (mapeamento para este repositório)

| Rótulo | Aqui significa | Exemplo |
| --- | --- | --- |
| `acervo` | Arquivo no repositório (livro, PDF, resumo), com `caminho` e `localizador` | `livros/The_Scaling_Curve.pdf`, p. 12 |
| `ext-oficial` | **Fonte primária** na web: paper (arXiv/anais), documentação oficial, model card. Exige `url`. | arXiv 2210.03629 (ReAct) |
| `ext-secundaria` | Blog, curso, vídeo de terceiros. Exige `url`. Não valida números de escala nem de benchmark. | post explicativo |
| `modelo` | Conhecimento do tutor, **não verificado**. Serve para explicar; questão e cartão ficam em rascunho. | — |

No campo `nota` da fonte, comece com o ID de `FONTES.md` ou `BIBLIOGRAFIA.md` (`[F-018] seção 3`). Fonte usada que não está em `FONTES.md` é catalogada antes.
