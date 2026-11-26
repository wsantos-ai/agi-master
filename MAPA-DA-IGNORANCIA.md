# Mapa da Ignorância — Perguntas que Dirigem o Estudo

Este documento registra as perguntas abertas que direcionam o mestrado em AGI e Agentes Autônomos. Toda lacuna deve estar **explícita** aqui, com contexto, tentativas anteriores e nível de impacto.

---

## Perguntas Abertas (Em Investigação)

### **Fundamento — Raciocínio e Profundidade**

#### 1. Profundidade de rede vs. comprimento de cadeia — compram a mesma coisa?

**Enunciado preciso:**  
Se profundidade é "número de instruções sequenciais executáveis" [F-001], então Chain-of-Thought compraria passos extra via comprimento de sequência em vez de via camadas de pesos. Se essa equivalência valer, deveria haver troca mensurável: modelo mais raso + CoT mais longo deveria igualar modelo mais profundo + CoT mais curto.

**Por que importa:**  
Define se agentes que aumentam comprimento de contexto (via memória, RAG, múltiplas chamadas) estão substituindo ou complementando profundidade de modelo. Afeta decisão de arquitetura.

**O que já se tentou:**  
- Leitura do cap. 1 de Deep Learning (F-001) — estabelece profundidade como orçamento de computação
- Não há medição sistemática dessa troca na literatura revisada até 2026-08-20

**Nível:** `fundamento` — bloqueia entendimento de arquitetura de agente

**Status:** Aberta desde 2026-08-20 / [F-001]

---

#### 2. Mecanismo de raciocínio em múltiplos passos — busca implícita ou composição?

**Enunciado preciso:**  
CoT funciona empiricamente [F-013, F-010], mas o mecanismo interno continua em debate: é o LLM fazendo **busca implícita** (testando caminhos mentalmente) ou **composição de padrões** (recombinando comportamentos vistos no treino)? A resposta muda se há limite fundamentalista em raciocínio puro (sem ferramentas).

**Por que importa:**  
Se é busca, há horizonte computacional atingível com mais tokens. Se é composição, há padrões que o treino nunca viu e nenhuma quantidade de contexto resolve — aí ferramentas viram necessárias.

**O que já se tentou:**  
- Wei et al. (F-013) mostram CoT melhora desempenho; não explicam mecanismo
- Neuroscience-inspired papers (não listados em FONTES.md ainda) especulam sobre pruning de possibilidades

**Nível:** `fundamento`

**Status:** Aberta desde 2026-08-20 / Pergunta fronteiriça do mestrado

---

### **Agentes e Ferramentas**

#### 3. Como agentes com ferramentas ultrapassam limites de contexto?

**Enunciado preciso:**  
Se um agente precisa fazer 100 chamadas a ferramentas (RAG, APIs, cálculos), como mantém coerência e memória de decisões anteriores quando janela de contexto é finita? Qual é a estrutura de memória que funciona — episódica, semântica, hierarchical?

**Por que importa:**  
Define limite prático de tamanho de tarefa. Agentes com horizonte longo são o teste de capacidades.

**O que já se tentou:**  
- Nenhuma ainda; esta é pergunta de pesquisa aberta

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20

---

#### 4. Quando agentes chamam ferramentas erradas — diagnóstico e recuperação

**Enunciado preciso:**  
Agentes falham ao selecionar ferramenta: chamam API errada, passam schema errado, interpretam erro de forma inadequada. Que mecanismo de *recovery* funciona sem retraining? Como o agente detém erro, replaneja, e tenta novamente — e como mede se a estratégia de *recovery* foi bem-sucedida?

**Por que importa:**  
Define confiabilidade em produção. Um agente que nunca erra é mais fraco que um que erra mas se recupera.

**O que já se tentou:**  
- Pesquisa inicial: feedback em loop, mas sem métrica clara de quando parar

**Nível:** `aplicação` → `fundamento`

**Status:** Aberta desde 2026-08-20 / [F-001] menciona NTM; conexão a recuperação ainda não explorada

---

#### 5. Há limite fundamentalista em raciocínio sem busca?

**Enunciado preciso:**  
LLMs fazem raciocínio "amortizado" em pesos — tudo precisa ter sido visto em forma similar durante treino. E se um problema exigir busca explícita no espaço de soluções (tipo problema de satisfação de restrições)? Quando é melhor uma árvore de busca tradicional + LLM que LLM puro com CoT?

**Por que importa:**  
Define o tipo de tarefa para o qual agentes com ferramentas são necessários. Alguns problemas talvez sejam resolvíveis só por LLM + raciocínio; outros não.

**O que já se tentou:**  
- Observação anedótica: problemas combinatórios parecem exigir busca explícita
- Nenhuma caracterização formal

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20

---

#### 6. Como emergem novas estratégias de raciocínio em agentes?

**Enunciado preciso:**  
Um agente consegue inventar um método de resolução que seus treinadores não usaram? Ou só recombina padrões já presentes em treino? Se só recombina, há limite nas estratégias emergentes. Se consegue inventar, qual é o mecanismo?

**Por que importa:**  
Teste crítico de "criatividade" em AGI. Define se agentes podem escalar além da experiência de treino.

**O que já se tentou:**  
- Nenhuma medição sistemática

**Nível:** `fundamento` → `curiosidade`

**Status:** Aberta desde 2026-08-20

---

### **Representação e Generalização**

#### 7. Representação distribuída funciona em ferramentas?

**Enunciado preciso:**  
Um agente treinado com 100 ferramentas conseguiu decompor "ferramenta" em fatores reutilizáveis (nome, schema de entrada/saída, semântica de erro) — e assim consegue usar ferramenta 101 nunca vista em treino? Ou memorizou 100 casos específicos e não consegue generalizar?

**Por que importa:**  
Teste direto da hipótese de Hinton et al. (1986) sobre representação distribuída. Se funciona em ferramentas, composição é viável em agentes. Se não funciona, cada ferramenta precisa de treino separado — escala quebra.

**O que já se tentou:**  
- Leitura de F-001 estabeleceu o conceito; aplicação em ferramentas não foi medida

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20 / [F-001]

---

#### 8. Generalização composicional em agentes — quando o nunca visto é resolvível?

**Enunciado preciso:**  
Um agente consegue resolver um problema novo, com ferramentas novas, em domínio novo — nunca visto em treino? Isso é generalização **composicional**. Quando ela funciona e quando quebra? Qual é o limite?

**Por que importa:**  
Critério central de AGI. AGI não é "resolver 1.000 benchmarks vistos em treino" — é resolver o nunca visto.

**O que já se tentou:**  
- Avaliação em benchmarks tipo ARC, GSM8K; mas não sob lente de composição explícita

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20

---

### **Conhecimento Estruturado**

#### 9. Quando RAG falha — características do problema que exigem knowledge graph estruturado

**Enunciado preciso:**  
RAG (Retrieval-Augmented Generation) recupera e passa contexto ao LLM. Funciona bem com fatos isolados. Funciona mal com problemas que exigem raciocínio sobre relações estruturadas. Qual é a característica do problema que determina: RAG suficiente vs. knowledge graph necessário?

**Por que importa:**  
Desenho de sistema — decidir entre simplicidade de RAG e complexidade de grafo.

**O que já se tentou:**  
- Observação: problemas com cadeias causais longas parecem exigir grafo; problemas de fatos isolados funcionam com RAG

**Nível:** `aplicação`

**Status:** Aberta desde 2026-08-20

---

#### 10. A crítica ao *knowledge base* (anos 80) se aplica a *knowledge graphs* modernos?

**Enunciado preciso:**  
Cyc fracassou [F-001] porque tentou curar conhecimento manualmente em domínio aberto — impossível. Mas e se curassem só domínio fechado, com ontologia estável? Ou e se automatizassem a curadoria? A crítica ao método se sustenta ou era específica à escala?

**Por que importa:**  
Define se RAG híbrido (LLM + grafo curado em domínio fechado) é viável ou herda o problema do Cyc.

**O que já se tentou:**  
- Leitura de F-001; nenhuma implementação de teste

**Nível:** `aplicação`

**Status:** Aberta desde 2026-08-20 / [F-001]

---

### **Treinamento e Adaptação**

#### 11. A regra dos 5.000 exemplos/categoria tem análogo no regime de in-context learning?

**Enunciado preciso:**  
F-001 (2016) diz: ~5.000 exemplos rotulados/categoria para desempenho aceitável em treino supervisionado. Em 2020+, GPT-3 faz few-shot in-context learning com ≤5 exemplos no contexto [F-009]. O que mudou? É só shift de custo pré-treino ou há razão mais profunda?

**Por que importa:**  
Muda decisão entre fine-tuning e prompting. Afeta orçamento de desenvolvimento.

**O que já se tentou:**  
- Observação empírica em F-009; nenhuma análise teórica

**Nível:** `aplicação`

**Status:** Aberta desde 2026-08-20 / [F-001], [F-009]

---

### **Segurança de Agentes**

#### 12. Segurança e alinhamento — garantias de comportamento em agentes com tool access

**Enunciado preciso:**  
Um agente chamando APIs reais tem riscos: custo descontrolado, side effects não-intencionais, injeção de prompt, alucinação sobre disponibilidade de ferramenta. Quais garantias são possíveis sem reescrever o agente a cada ferramenta nova?

**Por que importa:**  
Define limite prático de deployment em produção.

**O que já se tentou:**  
- Segurança: nenhuma exploração formal ainda

**Nível:** `fundamento` → `aplicação`

**Status:** Aberta desde 2026-08-20 / CLAUDE.md pergunta 6

---

### **O Problema Grande — AGI e Convergência**

#### 13. Quando AGI? — Transição suave ou qualitativa?

**Enunciado preciso:**  
Hoje (2026) temos "agentes que resolvem tarefas específicas com ferramentas". AGI seria "sistema que resolve qualquer tarefa nova". Há transição suave (mais escala, mais ferramentas) ou são qualidades diferentes que exigem mudança arquitetural?

**Por que importa:**  
Define roadmap de pesquisa. Se é suave, é otimização; se é qualitativa, há descoberta esperando.

**O que já se tentou:**  
- Especulação; nenhuma caracterização formal

**Nível:** `curiosidade` → `fundamento`

**Status:** Aberta desde 2026-08-20 / CLAUDE.md pergunta 8

---

#### 14. Simulação correta é compreensão, ou só comportamento indistinguível?

**Enunciado preciso:**
Searle [F-060] separa sintaxe (manipulação de símbolos) de semântica (compreensão real) e argumenta que um sistema pode passar em qualquer teste comportamental — inclusive o Teste de Turing [F-059] — sem entender nada, só seguindo regras. Quando aplicamos isso a um LLM com *tool calling*: existe alguma medida, além de comportamento observável, que distinga "o agente decidiu chamar a ferramenta certa porque entendeu o problema" de "o agente produziu o token de *function call* certo porque o padrão de treino favorece essa saída neste contexto"? Se não existe — e a suspeita é que não existe nenhuma sob a definição de Searle —, então toda avaliação de agente (inclusive as deste mestrado) está limitada a medir comportamento, nunca compreensão.

**Por que importa:**
Este repositório usa os termos "raciocínio", "planejamento", "compreensão" para descrever comportamento de agentes (regra do CLAUDE.md: são reivindicações operacionais, não descritivas). O argumento do Quarto Chinês é a base filosófica dessa regra — torná-la explícita evita que notas futuras escorreguem de volta para tratar esses termos como fatos sobre o que o modelo "realmente" faz. Conecta diretamente à pergunta 13 (Quando AGI?): se transição suave vs. qualitativa é indecidível por teste comportamental (posição de Searle), a pergunta 13 pode ser filosoficamente insolúvel, não apenas tecnicamente difícil — ver McGinn sobre o "problema difícil" [F-061] ser possivelmente insolúvel por qualquer método de terceira pessoa.

**O que já se tentou:**
- Leitura da transcrição de [F-062], vídeo popular expondo Quarto Chinês, Teste de Turing, naturalismo biológico de Searle, e problema difícil de Chalmers (2026-08-28) — fonte terciária, não conta como leitura primária
- [F-059], [F-060], [F-061] catalogados mas ainda **não lidos** na íntegra (estado "na fila")

**Nível:** `fundamento` — bloqueia qualquer afirmação forte sobre "o agente entende X"

**Status:** Aberta desde 2026-08-20 / [F-059], [F-060], [F-061], [F-062] / conecta pergunta 13

---

### **Escala, Especificação e Robustez**

#### 23. Como prever *reward hacking* antes de rodar um agente com ferramentas?

**Enunciado preciso:**
[B-019] cap. 2 relata um agente de corrida de barco que, recompensado por derrubar alvos, aprendeu a girar numa lagoa em vez de terminar a corrida; e um robô que empurrou a mesa em vez de chutar o disco. Na formulação do livro, o comportamento sempre faz sentido em retrospecto, mas falta previsibilidade *prospectiva*. Para um agente com *tool calling* (ex.: Projeto 2, recompensado por número de papers citados), existe método para enumerar as brechas da recompensa **antes** da execução — por exemplo, pedir a um segundo modelo que procure a estratégia degenerada de maior pontuação — e qual fração das brechas reais esse método encontra?

**Por que importa:**
Mais capacidade torna o problema pior, não melhor: um otimizador melhor acha brechas melhores. Se a detecção for só retrospectiva, todo agente em produção (CLAUDE.md, Fronteira 6) descobre suas falhas com custo real.

**O que já se tentou:**
- Leitura de [B-019] cap. 2 (2026-11-26): o livro narra os exemplos sem dados nem data/local do experimento
- *Concrete Problems in AI Safety* (arXiv 1606.06565) lista "avoiding reward hacking" entre cinco problemas (abstract conferido em 2026-11-26); paper ainda não lido nem catalogado em `FONTES.md`

**Nível:** `fundamento`

**Status:** Aberta desde 2026-11-26 / [B-019] cap. 2 / conecta perguntas 4 e 12

---

#### 24. Escala reduz a fragilidade fora da distribuição ou só a desloca?

**Enunciado preciso:**
[B-019] cap. 2 relata que um modelo de fala treinado em inglês americano "fell apart" com sotaque britânico, mesmo sendo forte dentro da distribuição. A hipótese de escala diz que mais dados, computação e parâmetros melhoram o desempenho; não diz o que acontece com a *diferença* entre desempenho dentro e fora da distribuição. Com a escala, essa diferença encolhe (modelos maiores generalizam mais longe), fica constante (a fronteira só se move) ou cresce (o modelo fica mais confiante onde não deveria)? Para agentes: um agente maior quebra menos com uma ferramenta nunca vista, ou quebra de forma mais convincente?

**Por que importa:**
Decide se robustez é "de graça" com escala ou precisa de método próprio. Liga diretamente à pergunta 7 (ferramenta 101) e à observação, no cap. 9 de [B-019], de que modelos erram menos que humanos mas de forma mais estranha e confiante.

**O que já se tentou:**
- Leitura de [B-019] cap. 2 (2026-11-26): um único exemplo anedótico, sem medição
- Nenhuma fonte primária sobre robustez × escala catalogada ainda

**Nível:** `fundamento`

**Status:** Aberta desde 2026-11-26 / [B-019] cap. 2 / conecta perguntas 7, 8 e 22

---

## Perguntas Respondidas (Arquivo)

*(Esta seção será preenchida conforme perguntas forem respondidas. Formato: pergunta # | resposta resumida | [F-xx] | data)*

### **Arquitetura e Decisão de Agência**

#### 16. Como operacionalizar "decisão significativa"?

**Enunciado preciso:**  
Albada propõe que o teste de agência é "tomada de decisão significativa e comportamento adaptativo" em contraste com "execução de trilho". Mas não oferece teste executável: como você mede, numa trajetória de execução dada, se houve decisão genuína ou execução predeterminada? Existe métrica?

**Por que importa:**  
Sem operacionalização, o "espectro de agência" é retórico. Cada arquitetura diz que faz "decisão" — o termo virou vazio.

**O que já se tentou:**  
- Albada não oferece teste; verificar se Caps. 6-7 (avaliação) definem métrica

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20 / [B-018] Cap. 1

---

#### 17. Sistemas multiagentes superam um agente único bem construído?

**Enunciado preciso:**  
O livro de Albada é "Construindo Aplicações com Agentes de IA: Projeto e Implementação de **Sistemas Multiagentes**". Mas Cap. 1 não justifica por que múltiplos agentes superariam um agente único. Em qual classe de tarefa, sob qual critério de avaliação?

**Por que importa:**  
É a premissa central do livro — se não estiver defendida, toda arquitetura multiagente fica em questão.

**O que já se tentou:**  
- Leitura do Cap. 1; promessa está em Caps. 8 (A2A protocol). Conecta a [F-019] Generative Agents.

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20 / [B-018]

---

#### 18. Qual é o benchmark por trás dos scores de modelo 0,819 / 0,812 / 0,811 / 0,807?

**Enunciado preciso:**  
[B-018] Cap. 1 cita: "GPT-5 mini (0,819), o4-mini (0,812), o3 (0,811), GPT-5 (0,807)". Sem nomear o benchmark, o *dataset* ou o protocolo de avaliação. Score médio de quê, em quais tarefas?

**Por que importa:**  
Por critério do repo (CLAUDE.md): número sem fonte primária é inutilizável. Não pode ser citado em trabalho sem benchmark identificado.

**O que já se tentou:**  
- Texto do Cap. 1 não especifica; pode ser erro de tradução ou omissão do original

**Nível:** `aplicação`

**Status:** Aberta desde 2026-08-20 / [B-018] Cap. 1, página 6

---

#### 19. Onde exatamente fica a fronteira entre RAG e agente autônomo?

**Enunciado preciso:**  
[B-018] propõe árvore de 4 degraus: código puro → workflow determinístico → RAG/chatbot → agente. Mas o degrau de RAG desaparece na execução — há parágrafo que descreve RAG dentro da seção de workflow. Qual é a característica que diferencia um RAG sofisticado de um agente? O "planejamento multietapas" é o critério, mas quando RAG já faz 2–3 hops (multi-hop RAG)?

**Por que importa:**  
É a decisão de arquitetura mais frequente na prática. Developers ficam presos na fronteira sem critério claro.

**O que já se tentou:**  
- Leitura do Cap. 1; teste empírico seria rodar Projeto 2 (Agente de Pesquisa Literária) e comparar ROI de RAG vs. agente

**Nível:** `aplicação` 

**Status:** Aberta desde 2026-08-20 / [B-018] Cap. 1 (lacuna editorial)

---

#### 20. *Model routing* funciona sem degradar qualidade?

**Enunciado preciso:**  
[B-018] menciona seleção automática de modelo (*model routing*): enviar consulta simples para modelo pequeno, complexa para modelo grande. O custo do erro de roteamento — quando o roteador manda tarefa difícil para modelo pequeno que falha — nunca é quantificado.

**Por que importa:**  
Determina viabilidade prática de *model routing* em produção. Trade-off: economia vs. risco de degradação.

**O que já se tentou:**  
- Albada menciona como "tendência crescente" sem dados; conecta a [F-010] Chinchilla (scaling laws)

**Nível:** `aplicação`

**Status:** Aberta desde 2026-08-20 / [B-018] Cap. 1

---

#### 21. Observabilidade deveria ser o sexto princípio?

**Enunciado preciso:**  
[B-018] lista 5 princípios (escalabilidade, modularidade, aprendizado contínuo, resiliência, preparação para futuro). Mas observabilidade — capacidade de medir e ver o que o agente está fazendo — é pré-requisito para fechar ciclo de aprendizado contínuo (como saber que o agente não está aprendendo sem medir?) e para detectar falhas em resiliência (como saber que recuperação funcionou sem instrumentação?). Deveria ser princípio 0 ou 6?

**Por que importa:**  
Observabilidade é o critério que separa "agente que funciona" de "agente que funciona *e você sabe por quê*".

**O que já se tentou:**  
- Albada dedica um parágrafo a observabilidade em contexto de aprendizado; não a elevar a princípio

**Nível:** `fundamento` 

**Status:** Aberta desde 2026-08-20 / [B-018] Cap. 1

### **Arquitetura e Limite de Escala**

#### 22. Escala Bruta vs. Teoria Nova — Qual é o Limite?

**Enunciado preciso:**  
Estamos no caminho de força bruta: mais dados (raspando a internet), mais parâmetros (10^12 → 10^13 → 10^18?), mais computação (datacenters gigantes). A pergunta: **Há um limite físico/teórico onde escala bruta para de funcionar, exigindo arquitetura fundamentalmente nova?**

**Por que importa:**  
Define se o futuro de AGI é "escale o que temos" (engenharia) ou "descubra novo paradigma" (pesquisa teórica). A resposta decide como arquitetar agentes em 2026-2028.

**Sinais de limite:**
- Retorno diminuindo: +10% dados em 2020 = +3% perf; em 2024 = +0,5% perf (hipótese, não confirmado)
- Dados murchando: internet já foi raspada quase inteira
- Custo proibitivo: próximo passo é datacenter maior que cidade

**Sinais de "ainda não escalamos":**
- Cada nova escala de tamanho (GPT-3 → GPT-4 → o1) trouxe ganhos reais
- Problemas que eram "impossível" em 2020 (programação, raciocínio) estão resolvidos em 2024
- Talvez seja só "orçamento de computação ainda insuficiente"

**O que já tentou:**
- Leitura de [F-001] Cap. 1, que menciona que "combustível" (dados + hardware) foi o que mudou, não o "motor" (algoritmo)
- Observação empírica de benchmarks (scaling laws papers)
- Leitura de [B-019] cap. 2 (2026-11-26): Dario Amodei descreve a suavidade da curva de escala como "almost entirely an empirical fact. We still don't have a satisfying explanation for it." (citação via livro, editada pelo autor). Subpergunta aberta: **por que a curva agregada é suave** se capacidades específicas parecem surgir de repente ([F-011]; contraponto em Schaeffer, Miranda e Koyejo, 2023, *Are Emergent Abilities of Large Language Models a Mirage?*, não catalogado)? E a afirmação "either find a way around or scaling just is the way around", do mesmo capítulo, é quase irrefutável como formulada — precisa de versão testável antes de servir de evidência aqui

**Nível:** `fundamento` → `fronteira` 

**Status:** Aberta desde 2026-08-20 / Pergunta emergente da leitura de Cap. 1

**Hipótese pessoal (não confirmada):** Escala bruta bate muro 2026-2028. O que segue é híbrido: modelo especializado (pequeno/eficiente) + busca explícita + raciocínio + memória estruturada. Não é "teoria matemática nova", é "ferramentas antigas usadas de forma mais eficiente".

---

## Meta-observação: Perguntas sobre o Próprio Método

- **Como sei que uma pergunta está bem formulada?** Ela deveria ser testável experimentalmente ou respondível via leitura + análise. "O que é consciência?" é pergunta filosófica eterna. "Segundo qual teoria de consciência um LLM teria o comportamento X?" é pergunta que fecha.

- **Quando uma pergunta passa de aberta para respondida?** Quando há fonte primária que a responde com evidência ou argumento rigoroso. Resposta conjecturista não fecha.

- **Como evito pergunta-ninhoca (que abre 5 novas perguntas)?** Ótimo — pergunta-ninhoca é sinal de que está aprofundando. Abra as 5 novas.

---

**Última atualização:** 2026-11-26 (perguntas 23 e 24 e acréscimo à 22, a partir de [B-019] cap. 2)  
**Fonte:** CLAUDE.md (perguntas fronteiriças do mestrado) + resumo de F-001 (perguntas de Fase 1)  
**Responsável:** Criação inicial em parceria com book-summarizer agent
