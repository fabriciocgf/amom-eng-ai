import os
import json
from google import genai
from google.genai import types
import pandas as pd
from dateutil.relativedelta import relativedelta
from datetime import datetime, date
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sentence_transformers import SentenceTransformer

# --- CONFIGURAÇÕES ---
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("ERRO: GOOGLE_API_KEY não encontrada no .env")

DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME")
DB_URL = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

EMBEDDING_MODEL_NAME = 'Qwen/Qwen3-Embedding-0.6B'
GENERATIVE_MODEL = "gemini-3-flash-preview"

class MultiAgentOrchestrator:
    def __init__(self):
        print("Inicializando MultiAgentOrchestrator...")
        self.engine = create_engine(DB_URL)
        self.embedder = SentenceTransformer(EMBEDDING_MODEL_NAME, trust_remote_code=True)
        self.client = genai.Client(api_key=GOOGLE_API_KEY)

    # ==========================================
    # AGENTE 1: PESQUISADOR DE DADOS (Data Gatherer)
    # ==========================================
    def agent_researcher_data(self, start_date, end_date, indicators):
        print(f"[Agente Pesquisador] Coletando dados numéricos SQL para o período {start_date} a {end_date}...")
        
        query = text("""
            SELECT 
                TO_CHAR(data_ref, 'YYYY-MM-DD') as data,
                indicador,
                valor,
                var_mensal,
                var_12m,
                media_12m,
                var_3m
            FROM fato_indicador_mensal
            WHERE data_ref BETWEEN :start AND :end
            AND indicador = ANY(:indicators)
            ORDER BY data_ref ASC
        """)
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(query, conn, params={
                    "start": start_date, 
                    "end": end_date, 
                    "indicators": indicators
                })
            
            if df.empty:
                return "Nenhum dado encontrado no banco SQL para o período."

            return df.to_markdown(index=False)
        except Exception as e:
            return f"Erro na coleta de dados numéricos: {e}"

    def agent_researcher_news(self, start_date, end_date, query_text, limit_per_month=15, max_per_source=5):
        print(f"[Agente Pesquisador] Coletando notícias via RAG...")
        try:
            s_dt = datetime.strptime(start_date, "%Y-%m-%d").date()
            e_dt = datetime.strptime(end_date, "%Y-%m-%d").date()
            
            all_context = ""
            current_date = s_dt

            while current_date <= e_dt:
                month_start = current_date.replace(day=1)
                if month_start < s_dt: month_start = s_dt
                
                month_end = month_start + relativedelta(months=1, days=-1)
                if month_end > e_dt: month_end = e_dt
                
                month_query_text = f"{query_text} {month_start.strftime('%B %Y')}"
                query_vector = self.embedder.encode(month_query_text).tolist()

                sql = text("""
                    WITH ranked_news AS (
                        SELECT 
                            TO_CHAR(data_publicacao, 'YYYY-MM-DD') as data,
                            origem,
                            titulo,
                            resumo,
                            1 - (embedding <=> :qv) as similaridade,
                            ROW_NUMBER() OVER (
                                PARTITION BY origem 
                                ORDER BY embedding <=> :qv ASC
                            ) as rn
                        FROM noticias
                        WHERE data_publicacao BETWEEN :start AND :end
                    )
                    SELECT data, origem, titulo, resumo, similaridade
                    FROM ranked_news
                    WHERE rn <= :max_per_source
                    ORDER BY similaridade DESC
                    LIMIT :limit
                """)
                
                with self.engine.connect() as conn:
                    results = conn.execute(sql, {
                        "start": month_start,
                        "end": month_end,
                        "qv": str(query_vector),
                        "limit": limit_per_month,
                        "max_per_source": max_per_source
                    }).fetchall()
                
                if results:
                    all_context += f"\n--- NOTÍCIAS DE {month_start.strftime('%m/%Y')} ---\n"
                    for row in results:
                        all_context += f"- [{row.data}] ({row.origem}) {row.titulo}: {row.resumo}\n"
                
                current_date = current_date + relativedelta(months=1)
                current_date = current_date.replace(day=1)

            if not all_context: return "Nenhuma notícia relevante encontrada."
            return all_context
        except Exception as e:
            return f"Erro na coleta vetorial: {e}"

    # ==========================================
    # AGENTE 2: ANALISTA (Fatos Técnicos e Correlações)
    # ==========================================
    def agent_analyst(self, start, end, data_md, news_text):
        print("[Agente Analista] Realizando análise técnica profunda...")
        prompt = f"""
Você é um Analista Macroeconômico Sênior com foco em análise quantitativa e econometria. 
Seu objetivo é transformar dados brutos em inteligência estratégica para o período de {start} a {end}.

<CONTEXTO_DADOS_SQL>
{data_md}
</CONTEXTO_DADOS_SQL>

<CONTEXTO_NARRATIVO_RAG>
{news_text}
</CONTEXTO_NARRATIVO_RAG>

### INSTRUÇÕES DE RACIOCÍNIO:
1. **Verificação de Desvios:** Calcule mentalmente o desvio dos indicadores em relação à 'media_12m'. Se o desvio for > 10%, priorize na análise.
2. **Nexo Causal:** Conecte os fatos das notícias (ex: política fiscal, decisões do COPOM) diretamente às variações observadas nos dados SQL.
3. **Pensamento Passo a Passo:** Antes de concluir, avalie como a 'var_3m' indica uma tendência de curto prazo que pode confirmar ou refutar a narrativa das notícias.

### ESTRUTURA DO OUTPUT:
- **Análise Quantitativa:** Compare valores atuais vs média histórica. Use termos como "aceleração", "arrefecimento" ou "estabilização".
- **Correlações Técnicas:** Explique a transmissão (ex: Câmbio -> IPCA -> Selic).
- **Síntese Narrativa:** Explique o "porquê" técnico baseado no RAG, evitando achismos.
- **Matriz de Riscos:** Liste 3 riscos fundamentados para o próximo trimestre.

**REGRA DE OURO:** Se houver conflito entre o SQL e a Notícia, o dado do SQL é a verdade absoluta. Seja técnico, denso e evite introduções genéricas.
"""
        return self._generate(prompt)

    # ==========================================
    # AGENTE 3: VALIDADOR DE DADOS (Multi-Source Auditor)
    # ==========================================
    def agent_validator(self, data_md, news_text, draft_text):
        print("[Agente Validador] Realizando auditoria multi-fonte (SQL + Notícias)...")
        prompt = f"""
Você é um Auditor de Dados e Fact-Checker Macroeconômico. 
Sua única função é encontrar inconsistências, alucinações ou omissões no relatório.

<FONTE_PRIMARIA_SQL>
{data_md}
</FONTE_PRIMARIA_SQL>

<FONTE_SECUNDARIA_NOTICIAS>
{news_text}
</FONTE_SECUNDARIA_NOTICIAS>

<RELATORIO_PARA_AUDITORIA>
{draft_text}
</RELATORIO_PARA_AUDITORIA>

### TAREFAS DE AUDITORIA:
1. **Conferência Numérica:** Cada número citado no relatório deve bater EXATAMENTE com o SQL. Erros de 0.1% devem ser reportados.
2. **Rastreabilidade:** Toda causa mencionada (ex: "devido à greve") deve estar presente no contexto de notícias.
3. **Detecção de Alucinação:** Identifique se o modelo inventou tendências que não estão suportadas pelos dados de variação (var_3m, var_12m).

### FORMATO DE RESPOSTA:
- Se tudo estiver correto: Responda apenas "APROVADO".
- Se houver erros: Responda "REPROVADO" seguido de uma lista numerada de inconsistências específicas e como corrigi-las.

**IMPORTANTE:** Não seja "educado" ou "prolixo". Seja binário: ou o dado está certo, ou está errado.
"""
        return self._generate(prompt)

    # ==========================================
    # AGENTE 4: EDITOR EXECUTIVO (Enriquecimento e Polimento)
    # ==========================================
    def agent_editor(self, content_text, feedback="NENHUM"):
        print("[Agente Editor] Transformando rascunho em Relatório Executivo denso...")
        prompt = f"""
Você é o Editor-Chefe de uma prestigiada publicação econômica. 
Sua missão é dar o polimento final, garantindo um tom institucional, sóbrio e altamente informativo.

<CONTEÚDO_TÉCNICO>
{content_text}
</CONTEÚDO_TÉCNICO>

<FEEDBACK_DO_AUDITOR>
{feedback}
</FEEDBACK_DO_AUDITOR>

### DIRETRIZES DE ESTILO:
1. **Correção Mandatória:** Se o feedback do auditor for "REPROVADO", sua primeira prioridade é corrigir os fatos indicados antes de qualquer edição de estilo.
2. **Densidade Analítica:** Substitua adjetivos (ex: "grande alta") por dados ou termos técnicos (ex: "expansão de X pontos percentuais").
3. **Fluidez e Coesão:** Conecte os parágrafos de forma que o relatório conte uma história única sobre o cenário econômico.
4. **Restrição Negativa:** NÃO utilize clichês de IA como "Em um mundo em constante mudança", "É importante destacar", "Em suma" ou "Por outro lado" de forma repetitiva.

### FORMATO FINAL (MARKDOWN):
# Boletim de Inteligência Macroeconômica
## 1. Panorama Executivo
## 2. Dinâmica de Indicadores e Tendências
## 3. Contexto Político-Econômico e Causalidade
## 4. Perspectivas e Análise de Risco
---
*Relatório auditado por IA Multiagente.*
"""
        return self._generate(prompt)

    # --- Utilitários ---
    def _generate(self, prompt_text, max_retries=5):
        import time
        import random
        for attempt in range(max_retries):
            try:
                response = self.client.models.generate_content(
                    model=GENERATIVE_MODEL,
                    contents=prompt_text
                )
                if response and response.text:
                    return response.text
                else:
                    raise ValueError("Resposta da IA vazia.")
            except Exception as e:
                wait_time = ((attempt + 1) * 3) + random.uniform(0, 1) 
                print(f"[IA] Erro (Tentativa {attempt+1}/{max_retries}): {e}. Aguardando {wait_time:.1f}s...")
                if attempt < max_retries - 1:
                    time.sleep(wait_time)
                else:
                    return f"🛑_FALHA_CRITICA_IA_🛑: {str(e)}"
        return "🛑_FALHA_CRITICA_IA_🛑: Excedeu limite de retries."

    def run_multi_agent_workflow(self, start_str, end_str, indicators, limit_per_month=15, max_per_source=5, max_attempts=3):
        """Orquestra o ciclo: Pesquisa -> Draft Analista -> Refino Editor -> [Loop Validação/Correção]"""
        
        # 1. Pesquisa (Ground Truth)
        data_md = self.agent_researcher_data(start_str, end_str, indicators)
        if "Erro" in data_md: return {"status": "ERRO_SQL", "final_bulletin": data_md}
        news_text = self.agent_researcher_news(start_str, end_str, "Cenário econômico Brasil inflação juros câmbio", limit_per_month, max_per_source)
        
        # 2. Analista (Fatos Técnicos)
        tech_draft = self.agent_analyst(start_str, end_str, data_md, news_text)
        if "🛑_FALHA_CRITICA_IA_🛑" in tech_draft: return {"status": "ERRO_IA", "final_bulletin": tech_draft}
        
        # 3. Editor (Primeiro Refino Obrigatório para garantir Profundidade)
        refined_content = self.agent_editor(tech_draft)
        if "🛑_FALHA_CRITICA_IA_🛑" in refined_content: return {"status": "ERRO_IA", "final_bulletin": refined_content}
        
        validation_history = []
        attempt = 1
        success = False

        # 4. Loop de Validação e Autocorreção (Auditoria sobre a versão refinada)
        while attempt <= max_attempts:
            v_report = self.agent_validator(data_md, news_text, refined_content)
            if "🛑_FALHA_CRITICA_IA_🛑" in v_report: return {"status": "ERRO_IA", "final_bulletin": v_report}
            
            validation_history.append(f"Tentativa {attempt}: {v_report}")
            
            if "APROVADO" in v_report.upper():
                success = True
                break
            
            # Se reprovado, o Editor corrige
            refined_content = self.agent_editor(refined_content, v_report)
            if "🛑_FALHA_CRITICA_IA_🛑" in refined_content: return {"status": "ERRO_IA", "final_bulletin": refined_content}
            attempt += 1

        return {
            "data_md": data_md,
            "news_text": news_text,
            "draft": tech_draft,
            "validation_report": "\n\n".join(validation_history),
            "final_bulletin": refined_content,
            "attempts": attempt if success else max_attempts,
            "status": "VALIDADO" if success else "ERRO_PERSISTENTE"
        }

    # Funções de Histórico
    def save_bulletin(self, start_dt, end_dt, indicators, data_ctx, news_ctx, content, validation_report):
        if isinstance(indicators, list):
            indicators = ", ".join(indicators)
            
        sql = text("""
            INSERT INTO historico_boletins 
            (periodo_inicio, periodo_fim, indicadores, contexto_dados, contexto_noticias, conteudo_boletim, auditoria_tentativas)
            VALUES (:s, :e, :ind, :d_ctx, :n_ctx, :cont, :audit)
        """)
        
        try:
            with self.engine.begin() as conn:
                conn.execute(sql, {
                    "s": start_dt, "e": end_dt, "ind": indicators,
                    "d_ctx": data_ctx, "n_ctx": news_ctx, "cont": content,
                    "audit": validation_report
                })
        except Exception as e:
            print(f"Erro ao salvar histórico: {e}")

    def get_history_list(self):
        sql = text("""
            SELECT id, data_geracao, periodo_inicio, periodo_fim 
            FROM historico_boletins 
            ORDER BY id DESC 
            LIMIT 20
        """)
        try:
            with self.engine.connect() as conn:
                result = conn.execute(sql).fetchall()
                return [
                    {
                        "id": row.id,
                        "label": f"#{row.id} | {row.data_geracao.strftime('%d/%m %H:%M')} | Ref: {row.periodo_inicio} a {row.periodo_fim}"
                    } 
                    for row in result
                ]
        except Exception as e:
            return []

    def get_bulletin_details(self, bulletin_id):
        sql = text("SELECT * FROM historico_boletins WHERE id = :id")
        try:
            with self.engine.connect() as conn:
                row = conn.execute(sql, {"id": bulletin_id}).mappings().one_or_none()
            return row
        except Exception as e:
            return None
