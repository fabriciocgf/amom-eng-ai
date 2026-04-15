import streamlit as st
import pandas as pd
from datetime import date, timedelta
from multi_agent import MultiAgentOrchestrator, GENERATIVE_MODEL

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="AMoM AI",
    page_icon="logo.svg",
    layout="wide"
)

# --- CSS CUSTOMIZADO (Dark Mode) ---
st.markdown("""
<style>
    .main { background-color: #0E1117; }
    .stButton>button {
        width: 100%; background-color: #FF4B4B; color: white; border-radius: 8px; border: none; font-weight: bold;
    }
    .stButton>button:hover { background-color: #FF2B2B; }
    h1, h2, h3 { color: #FAFAFA !important; }
    
    /* Abas Customizadas */
    div[role="radiogroup"] > label > div:first-child { display: none !important; }
    div[role="radiogroup"] {
        flex-direction: row; justify-content: center; gap: 10px;
        background-color: transparent; padding: 10px 0;
        border-bottom: 1px solid #444; margin-bottom: 20px;
    }
    div[role="radiogroup"] label {
        background-color: #262730; color: #FAFAFA !important;
        padding: 10px 25px; border-radius: 8px 8px 0 0;
        border: 1px solid #444; border-bottom: none; cursor: pointer;
        min-width: 150px; text-align: center; display: flex;
        justify-content: center; align-items: center;
    }
    div[role="radiogroup"] label:hover {
        background-color: #333; border-color: #FF4B4B; color: #FF4B4B !important;
    }
    div[role="radiogroup"] label:has(input:checked) {
        background-color: #FF4B4B !important; color: white !important;
        border-color: #FF4B4B !important; font-weight: bold;
    }
    div[role="radiogroup"] label[data-testid="stMarkdownContainer"] p { margin: 0; }
</style>
""", unsafe_allow_html=True)

# --- CACHE ---
@st.cache_resource
def load_backend():
    return MultiAgentOrchestrator()

try:
    orchestrator = load_backend()
except Exception as e:
    st.error(f"Erro ao conectar com o backend: {e}")
    st.stop()

# --- SIDEBAR ---
with st.sidebar:
    col1, col2, col3 = st.columns([1, 3, 1])
    with col2:
        st.image("logo.svg", width=200)
    st.markdown("---")

    # 1. NOVA ANÁLISE
    st.subheader("⚙️ Nova Análise")
    default_end = date(2024, 12, 31)
    default_start = date(2024, 10, 1)
    start_date = st.date_input("Data Início", default_start)
    end_date = st.date_input("Data Fim", default_end)
    
    INDICADORES_MAP = {
        "ipca": "Inflação (IPCA)", "selic_meta": "Taxa Selic (Meta)",
        "cambio_dolar_mensal": "Câmbio (Dólar)", "ibc_br": "Atividade (IBC-Br)",
        "divida_bruta_pib": "Dívida (% PIB)", "igpm": "IGP-M", "desemprego": "Desemprego"
    }
    selected_indicators = st.multiselect(
        "Selecione Indicadores:",
        options=list(INDICADORES_MAP.keys()),
        format_func=lambda x: INDICADORES_MAP.get(x, x),
        default=["ipca", "selic_meta", "cambio_dolar_mensal"]
    )
    
    with st.expander("Ajustes RAG (Avançado)"):
        limit_docs = st.slider("Notícias por Mês", 20, 80, 40)
        max_source = st.slider("Max. por Fonte/Mês", 5, 20, 10)

    btn_gerar = st.button("INICIAR ANÁLISE 🚀")

    # 2. HISTÓRICO
    st.markdown("---")
    st.subheader("📜 Histórico")
    history_options = orchestrator.get_history_list()
    
    if history_options:
        def format_label(i):
            item = history_options[i]
            raw = item['label']
            try:
                parts = raw.split(" | ")
                if len(parts) >= 3:
                    id_txt = parts[0].strip()
                    data_txt = parts[1].strip()
                    ref_txt = parts[2].replace("Ref:", "").strip()
                    return f"📅 {data_txt} • 📊 {ref_txt} ({id_txt})"
            except: pass
            return raw 

        selected_hist_idx = st.selectbox("Versões anteriores:", options=range(len(history_options)), format_func=format_label)
        
        if st.button("🔄 Carregar"):
            hist_id = history_options[selected_hist_idx]['id']
            with st.spinner("Carregando..."):
                record = orchestrator.get_bulletin_details(hist_id)
                if record:
                    st.session_state.boletim_gerado = record.conteudo_boletim
                    st.session_state.contexto_dados = record.contexto_dados
                    st.session_state.contexto_noticias = record.contexto_noticias
                    st.session_state.validation_report = record.auditoria_tentativas if hasattr(record, 'auditoria_tentativas') else ""
                    st.session_state.draft = ""
                    st.success("Carregado!")
                    st.rerun()

# --- LÓGICA PRINCIPAL (MULTI-AGENT WORKFLOW) ---
if "boletim_gerado" not in st.session_state: st.session_state.boletim_gerado = ""
if "draft" not in st.session_state: st.session_state.draft = ""
if "validation_report" not in st.session_state: st.session_state.validation_report = ""
if "contexto_dados" not in st.session_state: st.session_state.contexto_dados = ""
if "contexto_noticias" not in st.session_state: st.session_state.contexto_noticias = ""

if btn_gerar:
    if not selected_indicators: st.warning("Selecione indicadores.")
    elif start_date > end_date: st.error("Data inválida.")
    else:
        s_str, e_str = start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")
        
        status_text = st.empty()
        progress_bar = st.progress(0)
        
        # Passo 1: Pesquisa
        status_text.markdown("### 🕵️‍♂️ Agente Pesquisador: Coletando Dados...")
        progress_bar.progress(10)
        st.session_state.contexto_dados = orchestrator.agent_researcher_data(s_str, e_str, selected_indicators)
        st.session_state.contexto_noticias = orchestrator.agent_researcher_news(s_str, e_str, "Cenário econômico Brasil inflação juros câmbio", limit_per_month=limit_docs, max_per_source=max_source)
        
        # Passo 2: Analista (Técnico)
        status_text.markdown("### ✍️ Agente Analista: Realizando Análise Técnica...")
        progress_bar.progress(25)
        draft = orchestrator.agent_analyst(s_str, e_str, st.session_state.contexto_dados, st.session_state.contexto_noticias)
        
        if "🛑_FALHA_CRITICA_IA_🛑" in draft:
            st.error(f"Erro na IA (Analista): {draft}")
            st.stop()
        st.session_state.draft = draft

        # Passo 3: Editor (Refino Obrigatório para Profundidade)
        status_text.markdown("### 👔 Agente Editor: Enriquecendo Relatório Executivo...")
        progress_bar.progress(40)
        current_content = orchestrator.agent_editor(st.session_state.draft)
        
        if "🛑_FALHA_CRITICA_IA_🛑" in current_content:
            st.error(f"Erro na IA (Editor): {current_content}")
            st.stop()

        # Passo 4: Ciclo de Validação e Auto-Correção
        attempt = 1
        max_attempts = 3
        validation_history = []
        
        while attempt <= max_attempts:
            status_text.markdown(f"### 🔎 Agente Validador: Verificando Fatos (Tentativa {attempt}/{max_attempts})...")
            progress_bar.progress(40 + (attempt * 15))
            
            v_report = orchestrator.agent_validator(
                st.session_state.contexto_dados, 
                st.session_state.contexto_noticias, 
                current_content
            )
            
            if "🛑_FALHA_CRITICA_IA_🛑" in v_report:
                st.error(f"Erro na IA (Validador): {v_report}")
                st.stop()
                
            validation_history.append(f"#### Tentativa {attempt}:\n{v_report}")
            
            if "APROVADO" in v_report.upper():
                st.toast(f"✅ Relatório validado na tentativa {attempt}!", icon="🎉")
                break
            else:
                st.toast(f"⚠️ Erro detectado. Editor corrigindo...", icon="🔧")
                status_text.markdown(f"### 👔 Agente Editor: Aplicando Correções Factuais (Tentativa {attempt})...")
                current_content = orchestrator.agent_editor(current_content, v_report)
                
                if "🛑_FALHA_CRITICA_IA_🛑" in current_content:
                    st.error(f"Erro na IA (Editor): {current_content}")
                    st.stop()
                attempt += 1

        # Finalização
        st.session_state.validation_report = "\n\n---\n\n".join(validation_history)
        st.session_state.boletim_gerado = current_content
        
        progress_bar.progress(100)
        status_text.empty()
        progress_bar.empty()
        
        if "Erro" not in st.session_state.boletim_gerado:
            orchestrator.save_bulletin(
                start_date, end_date, selected_indicators, 
                st.session_state.contexto_dados, st.session_state.contexto_noticias, 
                st.session_state.boletim_gerado, st.session_state.validation_report
            )
            st.success(f"Workflow Concluído com Sucesso!")

# --- INTERFACE ---
st.title("Assistente de Monitoramento Macroeconômico")

opcoes = {
    "📄 Relatório Final": "Relatório", 
    "🔎 Auditoria de Agentes": "Auditoria de Agentes", 
    "💬 Chat IA": "Chat"
}
aba = st.radio("Nav", list(opcoes.keys()), format_func=lambda x: opcoes[x], horizontal=True, label_visibility="collapsed")

if aba == "📄 Relatório Final":
    if st.session_state.boletim_gerado:
        st.markdown(st.session_state.boletim_gerado.replace("$", "\$"))
        st.markdown("---")
        st.download_button("📥 Download Markdown", st.session_state.boletim_gerado, "boletim_final.md")
    else: st.info("👈 Inicie um novo Workflow no menu lateral.")

elif aba == "🔎 Auditoria de Agentes":
    if not st.session_state.boletim_gerado:
        st.info("Nenhum workflow foi executado ainda.")
    else:
        st.markdown("Acompanhe o processo de tomada de decisão e validação de dados:")
        
        with st.expander("1. Dados Brutos (Agente Pesquisador)", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**SQL (Indicadores Numéricos):**")
                st.code(st.session_state.contexto_dados, language="markdown")
            with col2:
                st.markdown("**RAG (Notícias):**")
                with st.container(height=300):
                    st.markdown(st.session_state.contexto_noticias.replace("$", "\$"))

        with st.expander("2. Rascunho Técnico (Agente Analista)", expanded=False):
            st.markdown(st.session_state.draft.replace("$", "\$"))

        with st.expander("3. Log de Auditoria e Auto-Correção", expanded=True):
            v_report_esc = st.session_state.validation_report.replace("$", "\$")
            if "REPROVADO" in st.session_state.validation_report:
                st.error("Erros factuais detectados durante o loop:")
                st.markdown(v_report_esc)
            else:
                st.success("Histórico de Validação:")
                st.markdown(v_report_esc)

elif aba == "💬 Chat IA":
    st.subheader("Converse com os Agentes sobre o Relatório")
    if "messages" not in st.session_state: st.session_state.messages = []
    
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]): 
            st.markdown(msg["content"].replace("$", "\$"))

    if p := st.chat_input("Ex: Por que o validador aprovou os dados de IPCA?"):
        st.session_state.messages.append({"role": "user", "content": p})
        with st.chat_message("user"): st.markdown(p.replace("$", "\$"))
        
        with st.chat_message("assistant"):
            with st.spinner("Consultando dados..."):
                ctx = f"DADOS SQL: {st.session_state.contexto_dados}\nNOTÍCIAS: {st.session_state.contexto_noticias}\nRASCUNHO: {st.session_state.draft}\nVALIDAÇÃO QA: {st.session_state.validation_report}\nRELATÓRIO FINAL: {st.session_state.boletim_gerado}"
                prompt = f"Use este contexto de um workflow multi-agente:\n\n{ctx}\n\nRESPONDA A PERGUNTA: {p}"
                resp = orchestrator.client.models.generate_content(
                    model=GENERATIVE_MODEL,
                    contents=prompt
                ).text
                st.markdown(resp.replace("$", "\$"))
        st.session_state.messages.append({"role": "assistant", "content": resp})
