# AMoM AI: Arquitetura Técnica e Racional de Engenharia

## 🎯 Paradigma de Produção Editorial Autônoma
A arquitetura do AMoM AI evoluiu do paradigma de "Chatbot com RAG" para uma **"Esteira de Produção Editorial Multiagente"**. Em ambientes bancários, a qualidade de um relatório é medida por dois vetores: **Precisão Factual** e **Profundidade Analítica**. Esta arquitetura separa essas responsabilidades em agentes distintos para maximizar ambos.

---

## 🏗️ Stack Tecnológica e Modelos
*   **Orquestração:** Python com `MultiAgentOrchestrator` (classe personalizada).
*   **Modelo de Geração:** `gemini-3-flash-preview`.
*   **Modelo de Embedding:** `Qwen/Qwen3-Embedding-0.6B`, oferecendo alta performance para textos em português.
*   **Interface:** Streamlit com CSS customizado para modo escuro e navegação por abas.
*   **Banco de Dados:** PostgreSQL com extensão `pgvector`.

---

## 🏗️ Workflow de Refino Obrigatório (Mandatory Refinement)

### 1. Coleta e Ground Truth (Agente Pesquisador)
O sistema realiza duas coletas paralelas:
1.  **SQL Relacional:** Dados transacionais da tabela `fato_indicador_mensal`.
2.  **Busca Vetorial (RAG):** Recuperação de chunks da tabela `noticias` usando similaridade de cosseno (`<=>`). A busca é particionada por mês para evitar o "esquecimento" de dados históricos em períodos longos.

### 2. Inteligência de Dados (Agente Analista Técnico)
O prompt instrui este agente a realizar cálculos de tendência, comparando o valor atual com a média de 12 meses (`media_12m`) e variações trimestrais (`var_3m`) fornecidas diretamente pelo banco. O output é um rascunho fundamentado em estatísticas puras.

### 3. Expansão Executiva (Agente Editor-Chefe)
Este agente sempre processa o output do Analista. Sua missão é "vestir" os dados técnicos com uma linguagem executiva, expandindo parágrafos e conectando a narrativa com o contexto macro capturado via RAG.

### 4. Auditoria e Autocorreção (Self-Correction Loop)
O **Agente Validador** atua como o compliance final:
*   **Hierarquia de Verdade:** SQL Master Data > Contexto RAG. 
*   **Lógica do Loop:** Se o Validador detecta uma alucinação numérica ou narrativa, ele emite um relatório de reprovação. O **Agente Editor** recebe este feedback e gera uma nova versão corrigida. Este ciclo ocorre até 3 vezes, garantindo a convergência factual.

---

## 🧠 Estratégias de Prompt Engineering
*   **Chain-of-Thought (CoT):** O Analista é forçado a raciocinar sobre a relação entre os indicadores antes de escrever a conclusão.
*   **Few-Shot & Role Play:** Personas específicas (Auditor "frio", Editor "executivo") garantem que os modelos não se desviem do tom institucional esperado.

---

## 🛡️ Governança e Resiliência
*   **Audit Trail:** Persistimos não apenas o relatório final na tabela `historico_boletins`, mas também o log de auditoria (todas as tentativas e reprovações). Isso permite auditar o "processo de pensamento" da IA.
*   **Resiliência Técnica:** Implementação de 5 retries com backoff exponencial aleatório para tratar instabilidades de API (erros 503/429).
*   **Snapshot de Dados:** O relatório salvo contém cópias dos dados SQL e notícias utilizados na época, garantindo que a análise possa ser recriada mesmo se o banco de dados original mudar.

---
**Documentação técnica desenvolvida para o Case de Engenheiro de IA Santander.**
