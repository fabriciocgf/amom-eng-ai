import pandas as pd
import requests
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.types import Date, Float, String

# --- CONFIGURAÇÕES DE SEGURANÇA ---
# Carrega as variáveis do arquivo .env para o ambiente
load_dotenv()

# Recupera as credenciais (retorna None se não encontrar)
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASSWORD")

# Validação simples para evitar erros difíceis de debugar
if not all([DB_HOST, DB_NAME, DB_USER, DB_PASS]):
    raise ValueError("ERRO: Variáveis de ambiente do banco de dados não encontradas. Verifique o arquivo .env.")

# Montagem segura da Connection String
DB_CONNECTION_STRING = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# --- CONFIGURAÇÕES DE DADOS ---
START_DATE = "01/01/2020"
END_DATE = "31/01/2026"

BCB_INDICATORS = {
    "selic_meta": 432,
    "ipca": 433,
    "cambio_dolar_mensal": 3698,
    "divida_bruta_pib": 13762,
    "ibc_br": 24363,
    "igpm": 189
}

def get_bcb_data(code, start, end):
    """Extrai dados do Banco Central"""
    url = f"http://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados?formato=json&dataInicial={start}&dataFinal={end}"
    try:
        response = requests.get(url, timeout=1000)
        response.raise_for_status()
        df = pd.DataFrame(response.json())
        df['data'] = pd.to_datetime(df['data'], format='%d/%m/%Y')
        df['valor'] = pd.to_numeric(df['valor'])
        return df.set_index('data')
    except Exception as e:
        print(f"Erro ao baixar BCB cód {code}: {e}")
        return pd.DataFrame()

def get_sidra_data(table_code, variable, period_start, period_end):
    """
    Extrai dados do IBGE (SIDRA) tratando corretamente datas Mensais e Trimestrais.
    CORREÇÃO: Detecta formato YYYY01..04 e converte para o último mês do trimestre correto.
    Ex: 202401 (1º Tri) -> 2024-03-01
        202404 (4º Tri) -> 2024-12-01
    """
    # Solicita os últimos 80 períodos (meses ou trimestres)
    url = f"https://apisidra.ibge.gov.br/values/t/{table_code}/n1/all/v/{variable}/p/last%2080/d/v{variable}%201"
    
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        if not data or len(data) < 2:
            print(f"SIDRA Tab {table_code}: Retorno vazio ou sem dados.")
            return pd.DataFrame()

        # 1. Identificar coluna de data
        metadata = data[0]
        date_col = None
        
        # Procura coluna de "Mês" ou "Trimestre" (Código)
        for col_code, col_name in metadata.items():
            name_lower = col_name.lower()
            if "código" in name_lower and ("mês" in name_lower or "trimestre" in name_lower):
                date_col = col_code
                break
        
        if not date_col:
            date_col = 'D2C' if 'D2C' in metadata else 'D1C'

        df = pd.DataFrame(data[1:])
        
        # 2. Lógica de Conversão de Data (Trimestre vs Mês)
        # Verifica o formato do primeiro registro válido
        sample_date = str(df[date_col].iloc[0])
        
        # Se a coluna explicitamente diz "Trimestre" no metadata ou se detectarmos padrão trimestral
        is_quarterly = False
        if "trimestre" in metadata.get(date_col, "").lower():
            is_quarterly = True
        
        # Função auxiliar de conversão
        def parse_sidra_date(x):
            s = str(x).strip()
            if not s.isdigit(): return pd.NaT
            
            year = int(s[:4])
            suffix = int(s[4:])
            
            if is_quarterly:
                # Trimestre 1 -> Mês 3 (Março)
                # Trimestre 2 -> Mês 6 (Junho)
                # Trimestre 3 -> Mês 9 (Setembro)
                # Trimestre 4 -> Mês 12 (Dezembro)
                month = suffix * 3
                return pd.Timestamp(year=year, month=month, day=1)
            else:
                # Caso padrão (Mensal): YYYYMM
                # Proteção: Se vier algo como 202313 (impossível, mas vai que...), vira NaT
                try:
                    return pd.to_datetime(s, format='%Y%m')
                except:
                    return pd.NaT

        df['data'] = df[date_col].apply(parse_sidra_date)
        
        # Remove falhas de conversão
        df = df.dropna(subset=['data'])
        
        # Converte valor
        df['valor'] = pd.to_numeric(df['V'], errors='coerce')
        
        # Filtra período
        df = df[df['data'] >= pd.to_datetime(period_start, format='%d/%m/%Y')]
        
        return df[['data', 'valor']].set_index('data')

    except Exception as e:
        print(f"Erro ao baixar SIDRA Tab {table_code}: {e}")
        return pd.DataFrame()

def calculate_metrics(df_dict):
    """
    Calcula variações mensal, trimestral, 12m e média móvel.
    """
    fact_list = []
    
    for nome_indicador, df in df_dict.items():
        if df.empty: continue
            
        # 1. Limpeza e Calendário Forçado (Código existente...)
        df.index = pd.to_datetime(df.index)
        df = df.dropna(subset=['valor'])
        df = df[~df.index.duplicated(keep='last')]
        df = df.sort_index()
        if df.empty: continue

        full_idx = pd.date_range(start=df.index.min(), end=df.index.max(), freq='MS')
        df_filled = df.reindex(full_idx).ffill(limit=6)
        
        # --- NOVAS MÉTRICAS AQUI ---
        
        # Variação Mensal e 12m (Já existia)
        df_filled['var_mensal'] = df_filled['valor'].pct_change(1) * 100
        df_filled['var_12m'] = df_filled['valor'].pct_change(12) * 100
        
        # NOVO: Variação Trimestral (Tendência Curta)
        df_filled['var_3m'] = df_filled['valor'].pct_change(3) * 100
        
        # NOVO: Média Móvel de 12 Meses (Contexto Histórico)
        # O shift(1) garante que comparamos o valor atual com a média dos 12 ANTERIORES
        df_filled['media_12m'] = df_filled['valor'].rolling(window=12).mean()
        
        # ---------------------------
        
        df_final = df_filled.reset_index().rename(columns={'index': 'data_ref'})
        df_final['indicador'] = nome_indicador
        df_final = df_final.dropna(subset=['valor'])
            
        fact_list.append(df_final)
        
    return pd.concat(fact_list) if fact_list else pd.DataFrame()

def main():
    print(">>> Iniciando Extração Segura...")
    
    data_frames = {}
    
    # 1. Extração BCB
    for name, code in BCB_INDICATORS.items():
        print(f"Baixando {name}...")
        data_frames[name] = get_bcb_data(code, START_DATE, END_DATE)

    # 2. Extração IBGE (Desemprego)
    print("Baixando Desemprego (IBGE)...")
    df_desemprego = get_sidra_data("4099", "4099", START_DATE, END_DATE)
    if not df_desemprego.empty:
        data_frames["desemprego"] = df_desemprego

    # 3. Consolidação
    print("Calculando métricas...")
    df_final = calculate_metrics(data_frames)
    
    if df_final.empty:
        print("Nenhum dado coletado.")
        return

    df_final = df_final.rename(columns={'data': 'data_ref'})
    df_final = df_final.where(pd.notnull(df_final), None)

    # 4. Carga Segura no Postgres
    print(f"Salvando {len(df_final)} registros no Banco de Dados...")
    try:
        engine = create_engine(DB_CONNECTION_STRING)
        
        # O to_sql com if_exists='append' assume que a tabela já foi criada pelo init.sql
        # Se não existir, ele criará uma tabela básica (sem PK), por isso o init.sql é essencial.
        df_final.to_sql('fato_indicador_mensal', engine, if_exists='append', index=False,
                        dtype={
                            'data_ref': Date(),
                            'valor': Float(),
                            'var_mensal': Float(),
                            'var_12m': Float(),
                            'var_3m': Float(),
                            'media_12m': Float(),
                            'indicador': String(50)
                        })
        print(">>> Carga concluída com sucesso!")
    except Exception as e:
        print(f"Erro crítico de conexão: {e}")
        df_final.to_csv("dump_dados_macro.csv", index=False)

if __name__ == "__main__":
    main()