import pandas as pd
import os
import sys
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Cores para o terminal
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"

def log(status, message):
    if status == "PASS":
        print(f"[{GREEN}PASS{RESET}] {message}")
    elif status == "FAIL":
        print(f"[{RED}FAIL{RESET}] {message}")
    elif status == "INFO":
        print(f"[{YELLOW}INFO{RESET}] {message}")

def get_engine():
    load_dotenv()
    
    # Recupera credenciais
    host = os.getenv("DB_HOST")
    name = os.getenv("DB_NAME")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    port = os.getenv("DB_PORT", "5432")

    if not all([host, name, user, password]):
        log("FAIL", "Variáveis de ambiente incompletas no .env")
        sys.exit(1)

    conn_str = f"postgresql://{user}:{password}@{host}:{port}/{name}"
    return create_engine(conn_str)

def test_connectivity(engine):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        log("PASS", "Conexão com o Banco de Dados estabelecida.")
        return True
    except Exception as e:
        log("FAIL", f"Não foi possível conectar: {e}")
        return False

def test_volume_and_examples(df):
    """Verifica se há dados e mostra exemplos"""
    if df.empty:
        log("FAIL", "A tabela 'fato_indicador_mensal' está vazia.")
        return False
    
    total_rows = len(df)
    log("PASS", f"Volume de dados: {total_rows} registros encontrados.")
    
    print(f"\n{YELLOW}>>> Amostra Recente dos Dados:{RESET}")
    # Mostra os 5 registros mais recentes de qualquer indicador
    print(df.sort_values(by='data_ref', ascending=False).head(5).to_string(index=False))
    print("-" * 50)
    return True

def test_consistency_duplicates(df):
    """Regra: Não pode haver o mesmo indicador na mesma data duas vezes"""
    duplicates = df[df.duplicated(subset=['data_ref', 'indicador'], keep=False)]
    
    if not duplicates.empty:
        log("FAIL", f"Duplicatas encontradas! Total: {len(duplicates)}")
        print(duplicates.head())
    else:
        log("PASS", "Consistência de Chave Única (Data + Indicador) verificada.")

def test_data_integrity(df):
    """Verifica nulos em colunas críticas"""
    null_values = df['valor'].isnull().sum()
    if null_values > 0:
        log("FAIL", f"Existem {null_values} registros com 'valor' nulo.")
    else:
        log("PASS", "Integridade: Todos os registros possuem valor numérico.")

def test_frequency_alignment(df):
    """
    Valida se a normalização de datas (Resample 'MS') funcionou.
    Verifica:
    1. Se todas as datas são dia 01.
    2. Se há buracos na série temporal (ex: gaps de 3 meses em dados trimestrais).
    """
    print(f"\n{YELLOW}>>> Verificação de Frequência e Alinhamento Temporal:{RESET}")
    
    # 1. Validação do Dia 1º (Normalization Check)
    # Se o ETL funcionou, não pode haver dia 05, 15, 31, etc.
    datas_invalidas = df[df['data_ref'].dt.day != 1]
    
    if not datas_invalidas.empty:
        log("FAIL", f"Encontrados {len(datas_invalidas)} registros fora do dia 1º do mês.")
        print("Exemplos de datas erradas:")
        print(datas_invalidas['data_ref'].unique()[:5])
    else:
        log("PASS", "Normalização OK: Todos os registros estão datados no dia 1º do mês.")

    # 2. Validação de Continuidade (Gap Check)
    # Verifica se existem saltos maiores que 35 dias entre um registro e outro do mesmo indicador
    has_error = False
    
    for indicador in df['indicador'].unique():
        # Pega os dados de um indicador e ordena
        subset = df[df['indicador'] == indicador].sort_values('data_ref')
        
        # Calcula a diferença em dias entre uma linha e a anterior
        subset['diff_dias'] = subset['data_ref'].diff().dt.days
        
        # Ignora a primeira linha (NaT) e procura gaps > 35 dias (tolerância para meses longos)
        gaps = subset[subset['diff_dias'] > 35]
        
        if not gaps.empty:
            log("FAIL", f"Indicador '{indicador}' tem buracos na série (Gap > 1 mês). O ffill falhou?")
            print(f"Datas onde ocorrem os saltos:\n{gaps[['data_ref', 'diff_dias']]}")
            has_error = True
            
    if not has_error:
        log("PASS", "Continuidade OK: Séries mensais e trimestrais estão contínuas (sem buracos).")

def test_logical_bounds(df):
    """Verifica se os indicadores estão dentro de limites sãos (Sanity Check)"""
    print(f"\n{YELLOW}>>> Análise por Indicador (Sanity Check):{RESET}")
    
    stats = df.groupby('indicador')['valor'].agg(['min', 'max', 'count', 'last'])
    # Adiciona a data mais recente para cada indicador
    last_dates = df.groupby('indicador')['data_ref'].max()
    stats['data_mais_recente'] = last_dates
    
    print(stats)
    
    # Validação simples: Selic negativa? (Impossível no BR atual)
    selic = df[df['indicador'] == 'selic_meta']
    if not selic.empty and selic['valor'].min() < 0:
         log("FAIL", "Alerta: Selic negativa encontrada. Verifique a fonte.")
    else:
         log("PASS", "Limites lógicos da Selic parecem ok (sem valores negativos).")

def test_noticias_quality(engine):
    """Valida volume e diversidade de fontes na tabela de notícias"""
    print(f"\n{YELLOW}>>> Qualidade da Tabela de Notícias (Vetorial):{RESET}")
    try:
        df_noticias = pd.read_sql("SELECT data_publicacao, origem FROM noticias", engine)
        
        if df_noticias.empty:
            log("FAIL", "Tabela 'noticias' está vazia!")
            return

        total = len(df_noticias)
        log("PASS", f"Volume: {total} registros (chunks) encontrados.")

        # Diversidade de Fontes
        fontes = df_noticias['origem'].value_counts()
        print(f"Fontes detectadas:\n{fontes.to_string()}")
        
        if len(fontes) < 2:
            log("FAIL", "Baixa diversidade de fontes (apenas uma encontrada). O pipeline de múltiplas fontes falhou?")
        else:
            log("PASS", f"Diversidade: {len(fontes)} fontes diferentes detectadas.")

    except Exception as e:
        log("FAIL", f"Erro ao validar notícias: {e}")

def test_vector_integrity(engine):
    """Verifica se os embeddings (pgvector) foram gerados corretamente"""
    print(f"\n{YELLOW}>>> Integridade Vetorial (pgvector):{RESET}")
    try:
        with engine.connect() as conn:
            # Conta nulos e vetores de tamanho errado (Qwen3-Embedding-0.6B usa 1024)
            res = conn.execute(text("""
                SELECT 
                    COUNT(*) FILTER (WHERE embedding IS NULL) as nulos,
                    COUNT(*) FILTER (WHERE array_length(embedding::float4[], 1) != 1024) as tamanho_errado
                FROM noticias
            """)).fetchone()
            
            # Acessando por atributo ou índice conforme versão da sqlalchemy
            nulos = res.nulos if hasattr(res, 'nulos') else res[0]
            tamanho_errado = res.tamanho_errado if hasattr(res, 'tamanho_errado') else res[1]

            if nulos > 0:
                log("FAIL", f"Existem {nulos} registros sem embedding (NULL)!")
            elif tamanho_errado > 0:
                log("FAIL", f"Existem {tamanho_errado} vetores com dimensões incorretas (Diferente de 1024)!")
            else:
                log("PASS", "Todos os registros possuem embeddings válidos (1024 dimensões).")
    except Exception as e:
        log("FAIL", f"Erro ao validar vetores: {e}")

def main():
    print("=== INICIANDO BATERIA DE TESTES AMoM AI ===\n")
    
    engine = get_engine()
    
    if not test_connectivity(engine):
        return

    try:
        # 1. Testes de Dados Estruturados
        query = "SELECT * FROM fato_indicador_mensal"
        df = pd.read_sql(query, engine)
        df['data_ref'] = pd.to_datetime(df['data_ref'])

        if test_volume_and_examples(df):
            test_consistency_duplicates(df)
            test_data_integrity(df)
            test_frequency_alignment(df)
            test_logical_bounds(df)

        # 2. Testes de Dados Não Estruturados (Notícias)
        test_noticias_quality(engine)
        test_vector_integrity(engine)
            
    except Exception as e:
        log("FAIL", f"Erro crítico na bateria de testes: {e}")

if __name__ == "__main__":
    main()