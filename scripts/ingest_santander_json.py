import json
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sentence_transformers import SentenceTransformer

# --- CONFIGURAÇÕES ---
INPUT_JSON = "./data/santander_chunks.json"
MODEL_NAME = 'Qwen/Qwen3-Embedding-0.6B'
EMBEDDING_DIM = 1024

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"

def get_db_engine():
    load_dotenv()
    return create_engine(f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")

def main():
    print(f"{YELLOW}>>> Ingestão Vetorial Santander (JSON -> DB){RESET}")
    
    # 1. Carregar JSON
    try:
        with open(INPUT_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
    except:
        print(f"Erro: {INPUT_JSON} não encontrado. Rode 'process_santander_pdfs.py' antes.")
        return
        
    if not data:
        print("JSON vazio.")
        return

    # 2. Carregar Modelo
    print("Carregando Qwen3...")
    model = SentenceTransformer(MODEL_NAME, trust_remote_code=True)
    engine = get_db_engine()

    # MUDANÇA: Limpar dados antigos do Santander para evitar duplicidade
    print("Limpando dados antigos do Santander Macro...")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM noticias WHERE origem = 'Santander Macro';"))

    print(f"Vetorizando {len(data)} chunks...")
    
    # 3. Batch Insert
    batch_size = 50
    total_inseridos = 0
    
    with engine.begin() as conn:
        for i in range(0, len(data), batch_size):
            batch = data[i : i + batch_size]
            
            # Contexto para Embedding: Título + Conteúdo do Chunk
            textos = [f"{item['titulo']}\n{item['resumo']}" for item in batch]
            embeddings = model.encode(textos)
            
            inserted_batch = 0
            for item, vector in zip(batch, embeddings):
                # Check de duplicidade (Opcional: evita reprocessar o mesmo chunk exato)
                # Como chunks não tem URL única, verificamos o conteúdo (hash seria melhor, mas texto serve)
                # Para performance, em produção use TRUNCATE ou IDs, aqui faremos INSERT direto
                
                conn.execute(text("""
                    INSERT INTO noticias (data_publicacao, titulo, resumo, url, origem, embedding)
                    VALUES (:data, :titulo, :resumo, :url, :origem, :embedding)
                """), {
                    "data": item['data'],
                    "titulo": f"{item['titulo']} (Trecho)",
                    "resumo": item['resumo'],
                    "url": item['url'],
                    "origem": item['origem'],
                    "embedding": str(vector.tolist())
                })
                inserted_batch += 1
            
            total_inseridos += inserted_batch
            print(f"Lote {i + len(batch)}/{len(data)} salvo.")

    print(f"\n{GREEN}>>> Sucesso! {total_inseridos} vetores do Santander ingeridos.{RESET}")

if __name__ == "__main__":
    main()