import json
import os
import re
from datetime import datetime
from pypdf import PdfReader

# --- CONFIGURAÇÕES ---
PDF_DIR = "./data/santander_pdfs/"
METADATA_FILE = os.path.join(PDF_DIR, "metadata.json")
OUTPUT_JSON = "./data/santander_chunks.json"

# Filtros
MIN_DATE_FILTER = datetime(2020, 1, 1).date()
MAX_PAGES_READ = 25
CHUNK_SIZE = 1000
OVERLAP = 200

# Regex (Mesmos de antes)
REGEX_DATA_EXTENSO = r"(\d{1,2})\s+de\s+([a-zA-Zç]+)\s+de\s+(\d{4})"
REGEX_DATA_CURTA = r"(\d{1,2})/(\d{1,2})/(\d{2,4})"
REGEX_URL_YYMMDD = r"/(\d{2})-(\d{2})-(\d{2})_"
REGEX_URL_DDMMYY = r"macro_(\d{2})(\d{2})(\d{2})"
MESES = {"janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"

def extract_publication_date(url, filename, text_content):
    """Lógica de detecção de data (URL > Texto)"""
    search_string = (url + filename).lower()
    
    # URL Patterns
    match = re.search(REGEX_URL_YYMMDD, search_string)
    if match: return datetime(2000 + int(match.group(1)), int(match.group(2)), int(match.group(3))).date()
    
    match = re.search(REGEX_URL_DDMMYY, search_string)
    if match: return datetime(2000 + int(match.group(3)), int(match.group(2)), int(match.group(1))).date()
    
    # Text Patterns
    header = text_content[:1000].lower()
    match = re.search(REGEX_DATA_EXTENSO, header)
    if match:
        d, m_nome, y = match.groups()
        if m_nome in MESES: return datetime(int(y), MESES[m_nome], int(d)).date()
            
    match = re.search(REGEX_DATA_CURTA, header)
    if match:
        d, m, y = match.groups()
        if len(y) == 2: y = "20" + y
        return datetime(int(y), int(m), int(d)).date()
            
    return datetime.now().date()

def chunk_text(text, chunk_size, overlap):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks

def main():
    print(f"{YELLOW}>>> Processando PDFs Santander (PDF -> JSON){RESET}")
    
    try:
        with open(METADATA_FILE, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
    except:
        print("Erro: metadata.json não encontrado.")
        return

    processed_data = []
    skipped = 0

    for item in metadata:
        filepath = os.path.join(PDF_DIR, item['filename'])
        if not os.path.exists(filepath): continue
        
        # 1. Extrair Texto
        try:
            reader = PdfReader(filepath)
            text_content = ""
            for page in reader.pages[:MAX_PAGES_READ]:
                extract = page.extract_text()
                if extract: text_content += extract + "\n"
        except Exception as e:
            print(f"Erro lendo {item['filename']}: {e}")
            continue
            
        if len(text_content) < 50: continue

        # 2. Detectar Data
        real_date = extract_publication_date(item['url'], item['filename'], text_content)
        
        if real_date < MIN_DATE_FILTER:
            skipped += 1
            continue
            
        # 3. Gerar Chunks
        chunks = chunk_text(text_content, CHUNK_SIZE, OVERLAP)
        print(f"- {real_date} | {item['filename'][:30]}... ({len(chunks)} chunks)")
        
        for chunk in chunks:
            processed_data.append({
                "data": real_date.strftime("%Y-%m-%d"),
                "titulo": item['titulo'],
                "resumo": chunk, # O chunk é o "resumo" no banco
                "url": item['url'],
                "origem": "Santander Macro"
            })

    # Salvar JSON Intermediário
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(processed_data, f, indent=2, ensure_ascii=False)
        
    print(f"\n{GREEN}>>> Sucesso! {len(processed_data)} chunks salvos em '{OUTPUT_JSON}'.{RESET}")
    print(f"(Ignorados por data antiga: {skipped})")

if __name__ == "__main__":
    main()