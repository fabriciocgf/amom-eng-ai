# AMoM AI: Guia da Aplicação Multiagente

## 📌 Introdução
O **AMoM AI** é o estado da arte em monitoramento macroeconômico automatizado. Composto por um **Workflow Multiagente** com capacidade de **Autocorreção (Self-Correction Loop)**, o sistema atua como uma esteira de produção editorial. Cada dado é extraído do banco transacional, analisado tecnicamente e refinado executivamente antes de passar por uma auditoria rigorosa de conformidade factual.

---

## 🚀 Funcionalidades Principais

### 1. Workflow Multiagente de Alta Fidelidade
A geração do relatório segue uma cadeia de comando especializada:
*   **🕵️ Agente Pesquisador:** Recupera o "Ground Truth" do banco SQL (indicadores numéricos) e as narrativas mais relevantes via RAG Vetorial (notícias e relatórios), utilizando busca particionada por mês.
*   **✍️ Agente Analista (Técnico):** Foca na inteligência de dados. Compara valores atuais com a `media_12m` e `var_3m`, explica acelerações ou convergências e busca correlações macroeconômicas (ex: impacto do Câmbio na Inflação).
*   **👔 Agente Editor (Executivo):** Transforma o rascunho técnico em um relatório executivo denso. Expande parágrafos, utiliza conectivos lógicos e garante o tom institucional. É o agente responsável por aplicar as correções do auditor.
*   **🔎 Agente Validador (Auditor):** Cruza a versão polida com as fontes originais (SQL e RAG). Se houver distorção de valores ou invenção de fatos (alucinações), o Validador reprova o texto e detalha os motivos para correção imediata.

### 2. Aba de Auditoria de Agentes
Transparência total ("Open Box") sobre o processo de decisão:
*   **Dados Brutos:** Visualize exatamente as tabelas Markdown geradas pelo SQL e os chunks de notícias recuperados pelo RAG.
*   **Rascunho Original:** Acesse o output bruto do Agente Analista antes do refino editorial.
*   **Log de Autocorreção:** Acompanhe o diálogo de auditoria, vendo quais pontos foram reprovados e como foram corrigidos em cada tentativa.

### 3. Recuperação Vetorial Inteligente (RAG Mensal)
Para evitar o viés de recência, o sistema itera mês a mês no período solicitado. Isso garante que eventos críticos de meses passados não sejam ignorados em favor de notícias mais volumosas do presente.

### 4. Chat IA com Memória de Workflow
O chat integrado permite interrogar o processo. Você pode perguntar: *"Quais indicadores o Analista considerou mais críticos?"* ou *"Por que o Validador reprovou a primeira versão deste relatório?"*.

---

## 📖 Guia de Uso Passo a Passo

1.  **Parâmetros de Análise:** No menu lateral, escolha o intervalo de datas.
2.  **Seleção de Indicadores:** Escolha entre **IPCA, Selic, Câmbio (Dólar), IBC-Br, Dívida/PIB, IGP-M e Desemprego**.
3.  **Configuração Avançada:** Ajuste a profundidade da pesquisa (número de notícias por mês).
4.  **Execução:** Clique em **"INICIAR ANÁLISE"**. Acompanhe o progresso em tempo real enquanto os agentes interagem.
5.  **Histórico:** Utilize o menu lateral para carregar versões anteriores salvas no banco de dados.
6.  **Inspeção e Exportação:** Verifique a fidelidade na aba de Auditoria e baixe o boletim final em Markdown.

---

## 🛡️ Confiabilidade e Guardrails
*   **Hierarquia de Verdade:** O dado SQL é a autoridade absoluta sobre indicadores realizados. O RAG é autoridade sobre narrativas e causalidade.
*   **Loop de Convergência:** O sistema tenta corrigir o relatório até 3 vezes antes de desistir, garantindo alta taxa de sucesso na validação factual.
*   **Snapshot de Governança:** Todos os parâmetros, contextos e logs de auditoria são persistidos para rastreabilidade futura.
