import json
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sentence_transformers import SentenceTransformer

# --- CONFIGURAÇÕES ---
INPUT_FILE = "./data/noticias_externas_full.json"
MODEL_NAME = 'Qwen/Qwen3-Embedding-0.6B'
EMBEDDING_DIM = 1024 # Dimensão do Qwen3

# Configuração de Chunking
CHUNK_SIZE = 1000  # Caracteres por pedaço
OVERLAP = 200      # Sobreposição para não cortar frases no meio

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
GRAY = "\033[90m"
RESET = "\033[0m"

def get_db_engine():
    load_dotenv()
    return create_engine(f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")

def create_chunks(titulo, texto_completo, chunk_size, overlap):
    """
    Divide o texto em pedaços.
    Estratégia: Prepend do Título em cada chunk para manter o contexto.
    """
    if not texto_completo: return []
    
    chunks = []
    start = 0
    text_len = len(texto_completo)
    
    while start < text_len:
        end = start + chunk_size
        
        # Pega o pedaço do texto
        slice_text = texto_completo[start:end]
        
        # Monta o chunk final: "TÍTULO\n\nTRECHO DO TEXTO..."
        # Isso ajuda a busca a saber do que se trata aquele parágrafo solto
        final_chunk = f"{titulo}\n\n{slice_text}"
        
        chunks.append(final_chunk)
        
        # Avança o cursor (menos o overlap)
        start += chunk_size - overlap
        
    return chunks

def main():
    print(f"{YELLOW}>>> Ingestão de Notícias com Chunking (JSON -> PgVector){RESET}")
    
    # 1. Carregar Dados
    if not os.path.exists(INPUT_FILE):
        print(f"Erro: {INPUT_FILE} não encontrado.")
        return
        
    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        noticias = json.load(f)
        
    if not noticias:
        print("JSON vazio.")
        return

    # 2. Carregar Modelo
    print(f"Carregando modelo {MODEL_NAME}...")
    model = SentenceTransformer(MODEL_NAME, trust_remote_code=True)
    engine = get_db_engine()

    # 3. Processamento
    total_chunks_inseridos = 0
    
    # Limpa dados antigos de RSS para evitar duplicidade de chunks
    # (Como quebramos em pedaços, é difícil checar duplicidade um a um, melhor limpar e recarregar)
    print("Limpando dados antigos de RSS/Google News...")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM noticias WHERE origem LIKE 'RSS%' OR origem LIKE '%InfoMoney%' OR origem LIKE '%Valor%'"))
    
    print(f"Processando {len(noticias)} notícias...")
    
    # Processa em lotes para não estourar memória
    batch_insert_buffer = []
    BATCH_SIZE_DB = 50 
    
    with engine.connect() as conn:
        for i, item in enumerate(noticias):
            
            # Decide qual texto usar (Resumo ou Full)
            texto_base = item.get('resumo', '')
            if len(texto_base) < 50: continue # Ignora vazios
            
            # Gera Chunks
            chunks = create_chunks(item['titulo'], texto_base, CHUNK_SIZE, OVERLAP)
            
            # Se não gerou chunks (texto muito curto), cria um único com o texto todo
            if not chunks:
                chunks = [f"{item['titulo']}\n\n{texto_base}"]

            # Gera Embeddings para todos os chunks dessa notícia
            embeddings = model.encode(chunks)
            
            # Prepara para inserção
            for chunk_text, vector in zip(chunks, embeddings):
                batch_insert_buffer.append({
                    "data": item['data'],
                    "titulo": item['titulo'], # O título original
                    "resumo": chunk_text,     # O chunk vai no campo 'resumo' do banco
                    "url": item['url'],
                    "origem": item['origem'],
                    "embedding": str(vector.tolist())
                })
            
            # Insere no banco quando o buffer encher
            if len(batch_insert_buffer) >= BATCH_SIZE_DB:
                stmt = text("""
                    INSERT INTO noticias (data_publicacao, titulo, resumo, url, origem, embedding)
                    VALUES (:data, :titulo, :resumo, :url, :origem, :embedding)
                """)
                conn.execute(stmt, batch_insert_buffer)
                conn.commit()
                total_chunks_inseridos += len(batch_insert_buffer)
                batch_insert_buffer = [] # Limpa buffer
                print(f"Inseridos: {total_chunks_inseridos} chunks...")

        # Insere o restante que sobrou no buffer
        if batch_insert_buffer:
            stmt = text("""
                INSERT INTO noticias (data_publicacao, titulo, resumo, url, origem, embedding)
                VALUES (:data, :titulo, :resumo, :url, :origem, :embedding)
            """)
            conn.execute(stmt, batch_insert_buffer)
            conn.commit()
            total_chunks_inseridos += len(batch_insert_buffer)

    print(f"\n{GREEN}>>> Sucesso Total!{RESET}")
    print(f"Notícias Processadas: {len(noticias)}")
    print(f"Chunks Vetorizados no Banco: {total_chunks_inseridos}")

if __name__ == "__main__":
    main()