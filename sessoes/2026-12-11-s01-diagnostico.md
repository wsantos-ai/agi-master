# S01: sexta, 11/12/2026. Diagnóstico inicial

Plano: `planos/plano-mestrado-v1.md` v1, semana 1, bloco de segunda (14/12), **antecipado** para 11/12. Início às 14:57:16 (relógio do sistema); tempo total não medido. O banco (`dados/estudos.sqlite`) é a fonte oficial; este arquivo é uma projeção.

**Fontes conferidas nesta sessão (`ext-oficial`, 2026-12-11):**
- [F-004] Vaswani et al. 2017, via `https://ar5iv.labs.arxiv.org/html/1706.03762`, seções 3.2.1 e 3.5. O PDF do arXiv não pôde ser lido como texto; sem número de página.
- [F-024] Guia de function calling da OpenAI. A URL de `FONTES.md` redireciona (301) para `https://developers.openai.com/api/docs/guides/function-calling`.

## Autoavaliação

Nota **2** (escala 0 a 5) nas 12 disciplinas. Gravada em `config/perfil.json`.

## Questões (sem consulta)

| Q | Tópico | Resposta | Gabarito | Resultado |
| --- | --- | --- | --- | --- |
| 1 | f1-backpropagacao | B | B | ✅ |
| 2 | f1-descida-gradiente | não sei | D | ⬜ |
| 3 | f1-atencao-multi-cabeca | não sei | A | ⬜ |
| 4 | f1-position-encoding | não sei | C (certo) | ⬜ |
| 5 | f2-geracao-sampling | E | E | ✅ |
| 6 | f2-chain-of-thought | C? | C | ✅ (com dúvida) |
| 7 | f3-react | B? | B | ✅ (com dúvida) |
| 8 | f3-tool-calling (discursiva) | texto | rubrica | 2/3 → abaixo do limiar 0,7 |

**4/8 acertos** (2 deles com `?`), 3 "não sei", discursiva com 2 de 3 pontos.

Discursiva, critério a critério: (a) quem executa = aplicação ✅; (b) o modelo devolve **chamada estruturada** (nome + argumentos JSON) a partir das ferramentas declaradas ❌; (c) resultado volta ao modelo, que responde ✅.

## Padrão observado

O resultado inverte a ordem do currículo: os 3 "não sei" estão na **Fase 1** (otimização e Transformer), e os acertos estão em Fases 2 e 3 (sampling, CoT, ReAct). Leitura provável `[hipótese]`: você conhece LLMs e agentes pelo uso, e a mecânica de baixo ainda é caixa-preta. Amostra de 8 questões: não muda o plano. A Fase 1 segue como está, e a semana 1 de simulados vai medir isso melhor.

## Caderno de erros

| Q | Causa | Ponto-chave |
| --- | --- | --- |
| 2 | desconhecimento (confirmada: "não sei") | Learning rate alta → o passo ultrapassa o mínimo → perda diverge |
| 3 | desconhecimento (confirmada: "não sei") | √dₖ evita que o softmax sature e o gradiente suma ([F-004] 3.2.1) |
| 4 | desconhecimento (confirmada: "não sei") | Sem posição, embaralhar a entrada só embaralha a saída ([F-004] 3.5) |
| 8 | desconhecimento (confirmada pelo estudante em 2026-12-11, após a sessão) | O modelo não chama nada: escreve um pedido estruturado |

## Flashcards (3 novos, ativos, fonte `ext-oficial`)

- `c-attn-sqrt-dk` · `c-pe-por-que-existe` · `c-function-calling-ciclo`

## Plano

Como o diagnóstico foi feito hoje, a semana 1 fica: seg 14/12 `f1-redes-neurais`, ter 15/12 `f1-backpropagacao` 1/2, qua 16/12 `f1-backpropagacao` 2/2, **qui 17/12 livre** (reservado ao abdi-concurso), sex 18/12 consolidação.

## Pendências

- ~~Confirmar a causa do erro da Q8.~~ Feito em 2026-12-11: desconhecimento (`estudos.py erro`, registrado em `alteracoes`).
- Antes de validar as questões 1, 2, 5, 6 e 7 (rascunho): conferir em [F-001], [F-013], [F-018] e catalogar uma fonte de sampling.
