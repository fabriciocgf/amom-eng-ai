import os
import sys
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Cores para Alerta
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"
BOLD = "\033[1m"

# --- CONFIGURAÇÃO DOS SCHEMAS ---

# 1. Tabela de Dados Numéricos (Macroeconomia)
# Inclui as métricas calculadas (var_3m, media_12m)
SQL_CREATE_MACRO = """
CREATE TABLE fato_indicador_mensal (
    data_ref DATE,
    indicador VARCHAR(50),
    valor FLOAT,
    var_mensal FLOAT,
    var_12m FLOAT,
    var_3m FLOAT,
    media_12m FLOAT,
    data_ingestao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_macro PRIMARY KEY (data_ref, indicador)
);
"""

# 2. Tabela de Dados Não Estruturados (Notícias/PDFs)
# Usa vector(1024) para o modelo Qwen3-0.6B
SQL_CREATE_NOTICIAS = """
CREATE TABLE noticias (
    id SERIAL PRIMARY KEY,
    data_publicacao DATE,
    titulo TEXT,
    resumo TEXT,
    url TEXT,
    origem VARCHAR(100),
    conteudo_full BOOLEAN DEFAULT FALSE,
    embedding vector(1024),
    data_ingestao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

def main():
    load_dotenv()
    
    # Configuração de Conexão
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT", "5432")
    dbname = os.getenv("DB_NAME")

    if not all([user, password, host, dbname]):
        print(f"{RED}ERRO: Variáveis de ambiente (.env) incompletas.{RESET}")
        return

    # Connection String
    db_url = f"postgresql://{user}:{password}@{host}:{port}/{dbname}"
    engine = create_engine(db_url)

    # --- TRAVA DE SEGURANÇA ---
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{RED}{BOLD}")
    print("!!! PERIGO: HARD RESET DO BANCO DE DADOS !!!")
    print("============================================")
    print(f"{RESET}")
    print(f"Você está prestes a APAGAR TODOS OS DADOS de:")
    print(f"  - {YELLOW}fato_indicador_mensal{RESET} (Selic, IPCA...)")
    print(f"  - {YELLOW}noticias{RESET} (Vetores, Links, Textos...)")
    print("\nEsta ação é irreversível.\n")

    confirm = input(f"Digite {RED}DELETAR{RESET} para continuar: ")

    if confirm != "DELETAR":
        print(f"\n{GREEN}Operação cancelada.{RESET}")
        return

    # --- EXECUÇÃO ---
    print(f"\n{CYAN}>>> Iniciando Reset...{RESET}")
    
    try:
        with engine.begin() as conn:
            # 1. Habilitar Extensão Vetorial (caso não exista)
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            print("✔ Extensão 'vector' verificada.")

            # 2. Derrubar Tabelas Antigas
            conn.execute(text("DROP TABLE IF EXISTS noticias CASCADE;"))
            conn.execute(text("DROP TABLE IF EXISTS fato_indicador_mensal CASCADE;"))
            print("✔ Tabelas antigas removidas.")

            # 3. Criar Tabelas Novas
            conn.execute(text(SQL_CREATE_MACRO))
            print("✔ Tabela 'fato_indicador_mensal' recriada.")
            
            conn.execute(text(SQL_CREATE_NOTICIAS))
            print(f"✔ Tabela 'noticias' recriada (Dimensão Vetor: 1024).")

            # 4. Criar Índices (Opcional, mas bom para performance futura)
            # Índice HNSW para busca vetorial rápida (distância cosseno)
            # Obs: Requer dados na tabela para ser eficiente, mas podemos deixar o template
            # conn.execute(text("CREATE INDEX ON noticias USING hnsw (embedding vector_cosine_ops);"))

    except Exception as e:
        print(f"\n{RED}❌ ERRO CRÍTICO DURANTE O RESET:{RESET}")
        print(e)
        return

    print(f"\n{GREEN}{BOLD}>>> SUCESSO! O Banco de Dados está limpo e pronto.{RESET}")
    print("Próximo passo: Rode 'uv run pipeline.py' para repopular os dados.")

if __name__ == "__main__":
    main()