import json
import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sentence_transformers import SentenceTransformer

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"

# --- CONFIGURAÇÕES DO MODELO ---
JSON_PATH = "./data/noticias_tradingeconomics.json"
# Modelo Qwen3 (Mais potente, multilingue)
MODEL_NAME = 'Qwen/Qwen3-Embedding-0.6B'
# Dimensão nativa do Qwen3 é 1024
EMBEDDING_DIM = 1024 

def get_db_engine():
    load_dotenv()
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT", "5432")
    dbname = os.getenv("DB_NAME")
    
    return create_engine(f"postgresql://{user}:{password}@{host}:{port}/{dbname}")

def main():
    print(f"{YELLOW}>>> Iniciando Ingestão Vetorial com QWEN3 (PgVector)...{RESET}")

    # 1. Carregar Modelo de Embedding
    print(f"Carregando modelo {MODEL_NAME} (pode demorar na 1ª vez)...")
    # trust_remote_code=True é OBRIGATÓRIO para modelos Qwen/Alibaba
    model = SentenceTransformer(MODEL_NAME, trust_remote_code=True)
    
    # 2. Conectar ao Banco
    engine = get_db_engine()
    
    # Limpeza seletiva (Opcional, mas útil para re-ingestão limpa)
    print("Limpando dados antigos do Trading Economics...")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM noticias WHERE origem = 'Trading Economics';"))

    # 3. Ler Dados
    try:
        with open(JSON_PATH, 'r', encoding='utf-8') as f:
            news_data = json.load(f)
    except FileNotFoundError:
        print(f"Erro: {JSON_PATH} não encontrado.")
        return

    print(f"Processando {len(news_data)} notícias...")
    
    # 4. Inserção em Batches
    batch_size = 20 # Reduzi um pouco pois o modelo é mais pesado
    total = len(news_data)
    
    with engine.begin() as conn:
        for i in range(0, total, batch_size):
            batch = news_data[i : i + batch_size]
            
            # Formato recomendado para Qwen: Passar o texto puro
            textos = [f"{n['titulo']}\n{n['resumo']}" for n in batch]
            
            # Gera vetores (1024 dimensões)
            embeddings = model.encode(textos)
            
            for n, vector in zip(batch, embeddings):
                vector_str = str(vector.tolist())
                
                query = text("""
                    INSERT INTO noticias (data_publicacao, titulo, resumo, url, origem, embedding)
                    VALUES (:data, :titulo, :resumo, :url, :origem, :embedding)
                """)
                
                conn.execute(query, {
                    "data": n['data'],
                    "titulo": n['titulo'],
                    "resumo": n['resumo'],
                    "url": n['url'],
                    "origem": "Trading Economics",
                    "embedding": vector_str
                })
            
            print(f"Indexado {min(i + batch_size, total)}/{total}...")

    print(f"\n{GREEN}>>> Sucesso! Embeddings Qwen3 salvos.{RESET}")
    
    # 5. Teste de Busca (Com Prompt de Query)
    print("\n--- Teste Rápido Qwen3 (RAG) ---")
    pergunta = "Inflação alta no brasil"
    
    # Qwen funciona melhor se avisarmos que é uma 'query' de busca
    # Alguns scripts usam prompt='Instruct: ...\nQuery: ...' mas o encode padrão já resolve bem para demo
    pergunta_vec = str(model.encode(pergunta).tolist())
    
    with engine.connect() as conn:
        result = conn.execute(text(f"""
            SELECT data_publicacao, titulo, resumo 
            FROM noticias 
            ORDER BY embedding <-> '{pergunta_vec}' 
            LIMIT 2;
        """))
        
        print(f"Pergunta: '{pergunta}'")
        for row in result:
            print(f"- [{row.data_publicacao}] {row.titulo}")

if __name__ == "__main__":
    main()