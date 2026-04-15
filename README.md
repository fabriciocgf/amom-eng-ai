# 🚀 AMoM AI: Assistente de MOnitoramento Macroeconômico

> **Solução Funcional de IA Generativa para o Case de Engenheiro de IA - Data Masters / Santander**

O **AMoM AI** é uma plataforma de inteligência editorial autônoma projetada para transformar o monitoramento macroeconômico. Ele resolve o desafio da alucinação em LLMs através de uma **Esteira Multiagente com Loop de Autocorreção**, integrando dados oficiais (SQL) e narrativas de mercado (RAG Vetorial).

---

## 🎯 Visão Geral e Problema
Analistas e jornalistas econômicos enfrentam dois gargalos: a dispersão de dados em fontes oficiais (BCB, IBGE) e a dificuldade de conectar esses números a fatos políticos e notícias em tempo real sem introduzir erros factuais.

O AMoM AI atua como um **"Redator Chefe de IA"**, onde:
1. **Dados Estruturados (SQL)** são a autoridade absoluta para indicadores.
2. **Dados Não Estruturados (Vector DB)** trazem a causalidade e o sentimento.
3. **Agentes Especializados** garantem que o produto final seja denso, executivo e 100% verídico.

---

## 🏗️ Arquitetura do Sistema

O projeto é dividido em duas camadas principais: a **Camada de Ingestão (ETL)** e a **Camada de Inteligência (Multiagente)**.

### 1. Pipeline de Dados (ETL)
Localizado em `scripts/`, o pipeline orquestrado pelo `pipeline.py` realiza:
*   **Extração:** APIs do Banco Central (SGS) e IBGE (SIDRA), Web Scraping de PDFs do Santander e Crawler de notícias via Selenium (InfoMoney, Valor Econômico).
*   **Transformação:** Cálculos estatísticos de tendência (`var_3m`, `media_12m`) realizados em Python para evitar erros de aritmética na LLM.
*   **Carga Híbrida:** 
    *   **PostgreSQL:** Séries temporais de indicadores (IPCA, Selic, Câmbio, etc.).
    *   **pgvector:** Embeddings de notícias e relatórios (1024 dimensões) gerados pelo modelo local **Qwen/Qwen3-Embedding-0.6B**.

### 2. Workflow Multiagente (Workflow de Autocorreção)
Localizado em `app/`, utiliza o modelo **Gemini 3 Flash Preview** em uma configuração de 4 agentes especializados:
*   **🕵️ Agente Pesquisador:** Coleta o *Ground Truth* do SQL e chunks relevantes do RAG.
*   **✍️ Agente Analista:** Realiza a análise técnica cruzando indicadores e notícias.
*   **👔 Agente Editor:** Refina o texto para um tom executivo e denso (Refino Obrigatório).
*   **🔎 Agente Validador:** Audita o relatório contra as fontes originais. Se detectar erro, força o Editor a corrigir (Loop de Autocorreção até 3x).

---

## 🚀 Funcionalidades Principais
*   **Geração de Boletins:** Relatórios automáticos por período e indicadores selecionados.
*   **Auditoria de Agentes (Open Box):** Transparência total permitindo ver o rascunho original, dados SQL brutos e os logs de correção do Auditor.
*   **Chat Macro Consciente:** Interface de chat que conhece todo o contexto do workflow gerado, permitindo perguntas sobre a origem de cada afirmação.
*   **RAG Temporal:** Busca vetorial particionada por mês para garantir precisão histórica.

---

## 🛠️ Stack Tecnológica
*   **Linguagem:** Python 3.12+ (Gerenciado via `uv`)
*   **Interface:** Streamlit (Custom Dark Mode)
*   **Banco de Dados:** PostgreSQL + pgvector
*   **Modelos de IA:** Gemini 3 Flash Preview (Geração) e Qwen3-0.6B (Embeddings Locais)
*   **Infraestrutura:** Docker & Docker Compose

---

## 📖 Como Executar

### Pré-requisitos
* Docker e Docker Compose instalado.
* Chave de API do Google Gemini (`GOOGLE_API_KEY`).

### Passo a Passo
1. **Configuração:**
   Crie um arquivo `.env` na raiz e na pasta `scripts/` (conforme `example.env` se disponível) com suas credenciais de banco e chaves de API.

2. **Subir Banco de Dados:**
   ```bash
   docker-compose up -d db
   ```

3. **Executar Pipeline de Dados:**
   ```bash
   uv run scripts/pipeline.py
   ```

4. **Iniciar Aplicação:**
   ```bash
   uv run streamlit run app/app.py
   ```

---

## 🛡️ Ética, Privacidade e Responsabilidade
*   **Hierarquia de Verdade:** O sistema é instruído a priorizar dados oficiais (SQL) sobre notícias em caso de divergência numérica.
*   **Neutralidade:** O Agente Auditor possui guardrails contra adjetivos partidários ou viés político.
*   **Disclaimer:** A ferramenta é de apoio técnico e produtividade; não emite recomendações de investimento.
*   **LGPD:** Processamento de dados públicos com governança de logs de auditoria persistidos.

---

## 📈 Melhorias Futuras
*   Implementação de métricas de avaliação RAG (RAGAS/TruLens).
*   Suporte a gráficos dinâmicos (Plotly) integrados ao chat.
*   Conexão direta com terminais de dados em tempo real (Bloomberg/Reuters API).

---
**Desenvolvido para o Case de Engenheiro de IA Santander por Fabricio.**
