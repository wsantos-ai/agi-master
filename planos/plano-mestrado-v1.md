# Plano do mestrado: rotina diária e simulados — v1

> Gerado em 2026-12-11. Vigência: 2026-12-14 a 2027-05-01 (20 semanas). Perfil `config/perfil.json` v2026-12-11.1; políticas v2026-12-11.1; catálogo `conteudos/mapa-topicos.json` v2026-12-11.2 (39 tópicos; a v2026-12-11.1 tinha 38).
> Método: `docs/rotina-de-estudo.md`. A grade da semana seguinte é revisada na sexta (consolidação).

## 1. Capacidade

| Dia | Minutos | Uso |
| --- | --- | --- |
| Seg a qui | 4 × 30 | Sessão de tópico |
| Sex | 30 | Consolidação semanal |
| Sáb | 90 | Simulado (60) + correção (30) |
| Dom | 0 | Descanso |
| **Semana** | **240** | Planejado = disponível. Não há folga: por isso atraso não acumula (seção 5). |

São 80 sessões de tópico, 20 consolidações e 19 simulados (não há simulado em 19/12).

**Fora da capacidade:** os Projetos 1 a 3 do CLAUDE.md não cabem em 30 min/dia. Ficam como trabalho opcional, fora da grade, com resultados no `BENCHMARK-LOG.md`. O Projeto 4 (desenho de experimento) está dentro da grade, na semana 20, porque é o critério de passagem da Fase 4.

## 2. Datas a observar

- **14 a 18/12/2026:** última semana antes da prova da ABDI (20/12). A sessão do mestrado não pode tomar o horário do abdi-concurso; se o dia apertar, o concurso tem prioridade e a sessão fica como não realizada.
- **19/12 (sáb):** véspera da prova. Sem simulado do mestrado.
- **25/12 e 01/01 (sex):** feriados. Sem consolidação; nada é empurrado.
- **31/12 (qui):** sessão de tópico marcada; se não acontecer, a semana 4 absorve.
- **08 e 09/02/2027 (carnaval)** e **26/03/2027 (Sexta-feira Santa):** se forem folga, a sessão fica como não realizada e a sexta reordena.

## 3. Grade

Legenda: `n/m` = sessão n de m do tópico. **SF** = simulado de fase (uma discursiva é o critério de passagem).

### Fase 1 — Fundamentos (semanas 1-4)

| Sem | Seg | Ter | Qua | Qui | Sex | Sáb |
| --- | --- | --- | --- | --- | --- | --- |
| 1 (14/12) | `f1-redes-neurais` (revisar a nota existente, Teste Feynman) | `f1-backpropagacao` 1/2 | `f1-backpropagacao` 2/2 | livre (abdi-concurso) | Consolidação | — (véspera ABDI) |
| 2 (21/12) | `f1-fundamentos-ml` | `f1-descida-gradiente` 1/2 | `f1-descida-gradiente` 2/2 | `f1-modelos-linguagem-classicos` | feriado | Simulado 01 |
| 3 (28/12) | `f1-transformer` 1/3 | `f1-transformer` 2/3 | `f1-transformer` 3/3 | `f1-atencao-multi-cabeca` 1/3 | feriado | Simulado 02 |
| 4 (04/01) | `f1-atencao-multi-cabeca` 2/3 | `f1-atencao-multi-cabeca` 3/3 | `f1-position-encoding` 1/2 | `f1-position-encoding` 2/2 | Consolidação | **Simulado 03 (SF1)** |

Ajuste de 2026-12-11 (sem mudar de versão): o diagnóstico foi antecipado para sexta, 11/12 (sessão S01). A grade da semana 1 andou um dia, e a quinta 17/12 ficou livre para a reta final do concurso.

Ajuste de 2026-12-11 (catálogo v2026-12-11.2): o tópico `f1-fundamentos-ml` (Cap. 5 de [F-001]: definição E/T/P de [B-027], capacidade, overfitting, máxima verossimilhança, viés e variância) entrou na segunda, 21/12, e passou a ser pré-requisito de `f1-descida-gradiente`. Para caber nos 4 slots sem empurrar a fase, `f1-modelos-linguagem-classicos` caiu de 2 sessões para 1. Descida de gradiente manteve 2 sessões porque foi um dos "não sei" do diagnóstico S01.

Critério SF1: "explique por que atenção multi-cabeça supera concatenação simples, sem ler o paper".

### Fase 2 — LLMs e raciocínio em linha (semanas 5-8)

| Sem | Seg | Ter | Qua | Qui | Sáb |
| --- | --- | --- | --- | --- | --- |
| 5 (11/01) | `f2-geracao-sampling` | `f2-llms-gpt3` | `f2-in-context-learning` 1/2 | `f2-in-context-learning` 2/2 | Simulado 04 |
| 6 (18/01) | `f2-leis-de-escala` 1/2 | `f2-leis-de-escala` 2/2 | `f2-emergent-abilities` 1/2 | `f2-emergent-abilities` 2/2 | Simulado 05 |
| 7 (25/01) | `f2-chain-of-thought` 1/2 | `f2-chain-of-thought` 2/2 | `f2-zero-shot-reasoning` | `f2-self-consistency` | Simulado 06 |
| 8 (01/02) | `f2-tree-of-thoughts` | `f2-least-to-most` | `f2-fine-tuning` | `f2-lora` | **Simulado 07 (SF2)** |

Critério SF2: "preveja, antes de testar, se o problema X é resolvido melhor com CoT ou one-shot, e justifique".

### Fase 3 — Agentes e tool calling (semanas 9-13)

| Sem | Seg | Ter | Qua | Qui | Sáb |
| --- | --- | --- | --- | --- | --- |
| 9 (08/02) | `f3-agentes-autonomos` 1/2 | `f3-agentes-autonomos` 2/2 | `f3-react` 1/3 | `f3-react` 2/3 | Simulado 08 |
| 10 (15/02) | `f3-react` 3/3 | `f3-tool-calling` 1/3 | `f3-tool-calling` 2/3 | `f3-tool-calling` 3/3 | Simulado 09 |
| 11 (22/02) | `f3-toolformer` | `f3-rag` 1/3 | `f3-rag` 2/3 | `f3-rag` 3/3 | Simulado 10 |
| 12 (01/03) | `f3-dense-passage-retrieval` | `f3-generative-agents` 1/2 | `f3-generative-agents` 2/2 | `f3-error-recovery` 1/2 | Simulado 11 |
| 13 (08/03) | `f3-error-recovery` 2/2 | `f3-avaliacao-raciocinio` 1/2 | `f3-avaliacao-raciocinio` 2/2 | `f3-5-principios-agentes` (revisão da nota pronta) | **Simulado 12 (SF3)** |

Critério SF3: "desenhe uma arquitetura de agente para um problema novo e justifique cada escolha".

### Fase 4 — Fronteiras de pesquisa (semanas 14-20)

| Sem | Seg | Ter | Qua | Qui | Sáb |
| --- | --- | --- | --- | --- | --- |
| 14 (15/03) | `f4-planejamento-llms` 1/3 | 2/3 | 3/3 | `f4-longo-horizonte` 1/3 | Simulado 13 |
| 15 (22/03) | `f4-longo-horizonte` 2/3 | 3/3 | `f4-composicao-generalizacao` 1/3 | 2/3 | Simulado 14 |
| 16 (29/03) | `f4-composicao-generalizacao` 3/3 | `f4-conhecimento-estruturado` 1/3 | 2/3 | 3/3 | Simulado 15 |
| 17 (05/04) | `f4-seguranca-agentes` 1/4 | 2/4 | 3/4 | 4/4 | Simulado 16 |
| 18 (12/04) | `f4-interpretabilidade` 1/3 | 2/3 | 3/3 | `f4-escala-bruta-vs-teoria` 1/2 (nota aberta) | Simulado 17 |
| 19 (19/04) | `f4-escala-bruta-vs-teoria` 2/2 | `f4-agi-perspectivas` 1/3 | 2/3 | 3/3 | Simulado 18 |
| 20 (26/04) | `f4-projeto-pesquisa` 1/4: hipótese | 2/4: baseline e variações | 3/4: métricas e análise | 4/4: custo e reprodutibilidade | **Simulado 19 (SF4)** |

Critério SF4: "identifique uma questão em aberto e proponha um experimento para investigá-la" (a proposta da semana 20 é defendida na discursiva).

Toda sexta é consolidação (exceto feriados).

## 4. Por que esta ordem

- Segue os pré-requisitos do catálogo: nenhum tópico entra antes dos seus `prerequisitos`.
- Tópicos que sustentam muitos outros (transformer, atenção, CoT, ReAct, tool calling, RAG) têm 3 sessões; tópicos que são variação de outro (zero-shot, self-consistency, least-to-most, Toolformer, DPR) têm 1.
- As notas que já existem (`redes-neurais`, `5-principios-agentes-eficazes`, `escala-bruta-vs-teoria-nova`) entram como revisão com Teste Feynman, não como estudo do zero.
- O simulado de fase cai no último sábado de cada fase, para medir o critério de passagem antes de abrir a fase seguinte.

## 5. Regras de adaptação

1. **Atraso não acumula.** Sessão perdida não vira sessão dupla. Na sexta, o tutor reordena a semana seguinte dentro dos 4 slots; o que não couber desce para depois, e a data de fim muda (registrada aqui, com nova versão do plano).
2. **Simulado manda no plano.** Tópico com 2 ou mais erros de causa `desconhecimento` ou `transferencia` no simulado ganha 1 sessão extra na semana seguinte, no lugar do tópico de menor prioridade.
3. **Critério de passagem não atingido** (discursiva do SF abaixo do limiar da rubrica): a fase seguinte começa mesmo assim, mas a 1ª sessão de cada semana dela abre com 10 min sobre o critério pendente, até ele passar num simulado.
4. **Tópico concluído** só quando a nota passa no Teste Feynman e o tópico tem pelo menos um acerto independente em simulado. Gerar ou abrir a nota não conta.
5. Mudança de disponibilidade: atualize `config/perfil.json` e gere a v2 deste plano.

## 6. Limitações

- A divisão em sessões é uma estimativa; tópicos de Fase 4 dependem de leituras ainda não feitas (muitas fontes estão em `fila` em `FONTES.md`).
- Questões são todas geradas pelo tutor. Não há banca, nem prova oficial comparável. Desempenho em simulado mede retenção e transferência dentro deste repositório, não "nível de mestrado".
- Sem cron: nada é lembrado automaticamente. O replanejamento acontece quando o estudante abre a sessão.
