import subprocess
import sys
import time
import socket
import os

# --- DETECÇÃO DE CAMINHOS ---
# SCRIPTS_DIR é onde este arquivo está (pasta 'scripts')
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
# BASE_DIR é a raiz do projeto (uma pasta acima de 'scripts')
BASE_DIR = os.path.dirname(SCRIPTS_DIR)

# --- CONFIGURAÇÃO ---
# Lista ordenada de execução
# (Nome da Etapa, Arquivo do Script, Crítico?)
PIPELINE_STEPS = [
    # 1. Dados Estruturados
    ("ETL Macro (BCB & IBGE)", "crawler_ingest_etl_macro_index.py", True),
    
    # 2. Fonte: Santander (PDFs)
    ("Crawler PDFs Santander", "crawler_santander_pdfs.py", False),
    ("Processamento PDF -> JSON", "process_santander_pdfs.py", True),
    ("Ingestão Vetorial Santander", "ingest_santander_json.py", True),
    
    # 3. Fonte: Notícias (RSS + Web)
    ("Pipeline Notícias Trading Economics", "crawler_noticias_tradingeconomics.py", True),
    ("Ingestão Vetorial Notícias Trading Economics", "ingest_noticias_tradingeconomics_vector.py", True),
    
    # 3.1 Fonte: Notícias Externas (RSS Full Scraper)
    ("Pipeline Notícias Externas (Scraper)", "crawler_rss_noticias_externas_full.py", False),
    ("Ingestão Vetorial Notícias Externas", "ingest_noticias_externas_chunks_vector.py", False),
    
    # 4. Validação Final
    ("Quality Assurance (QA)", "test_db_quality.py", True)
]

# Cores para o Terminal
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
RESET = "\033[0m"
BOLD = "\033[1m"

def check_postgres_ready(host, port, retries=5):
    """Verifica se a porta do Postgres está aberta antes de começar"""
    print(f"{CYAN}[INIT] Verificando Banco de Dados ({host}:{port})...{RESET}")
    for i in range(retries):
        try:
            with socket.create_connection((host, int(port)), timeout=2):
                print(f"{GREEN}>>> Banco de Dados Online!{RESET}")
                return True
        except (OSError, ConnectionRefusedError):
            print(f"{YELLOW}... aguardando banco iniciar ({i+1}/{retries}){RESET}")
            time.sleep(2)
    return False

def run_step(name, script_file, is_critical):
    """Executa um script Python via subprocess na raiz do projeto"""
    
    # Monta o caminho absoluto do script alvo (sempre na pasta scripts)
    script_path = os.path.join(SCRIPTS_DIR, script_file)
    
    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"{CYAN}>>> EXECUTANDO: {name}{RESET}")
    print(f"{CYAN}    Arquivo: {script_path}{RESET}")
    print(f"{BOLD}{'='*60}{RESET}")
    
    if not os.path.exists(script_path):
        print(f"{RED}✖ ERRO: O arquivo '{script_file}' não foi encontrado na pasta '{SCRIPTS_DIR}'.{RESET}")
        if is_critical:
            sys.exit(1)
        return False

    start_time = time.time()
    
    # Executa usando 'uv run'
    # Importante: cwd=BASE_DIR garante que os scripts achem a pasta 'data/' e '.env' corretamente
    command = ["uv", "run", script_path]
    
    try:
        result = subprocess.run(command, check=True, text=True, cwd=BASE_DIR)
        elapsed = time.time() - start_time
        print(f"\n{GREEN}✔ Sucesso: {name} (Tempo: {elapsed:.2f}s){RESET}")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"\n{RED}✖ ERRO FALHAL em {name}! Código de saída: {e.returncode}{RESET}")
        if is_critical:
            print(f"{RED}!!! Abortando Pipeline (Etapa Crítica) !!!{RESET}")
            sys.exit(1)
        else:
            print(f"{YELLOW}!!! Aviso: Etapa falhou, mas seguindo o fluxo...{RESET}")
            return False
            
    except FileNotFoundError:
        print(f"{RED}✖ ERRO: O executável 'uv' não foi encontrado no PATH.{RESET}")
        sys.exit(1)

def main():
    print(f"{BOLD}{GREEN}")
    print("   AMoM AI - ORQUESTRADOR DE DADOS   ")
    print("=====================================")
    print(f"Raiz do Projeto: {BASE_DIR}")
    print(f"Pasta de Scripts: {SCRIPTS_DIR}")
    print(f"{RESET}")

    # 1. Check de Ambiente
    from dotenv import load_dotenv
    # Carrega o .env da pasta scripts (onde ele está localizado)
    load_dotenv(os.path.join(SCRIPTS_DIR, '.env'))
    
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    
    if not check_postgres_ready(db_host, db_port):
        print(f"{RED}ERRO CRÍTICO: Não foi possível conectar ao Postgres.{RESET}")
        sys.exit(1)

    # 2. Pergunta de Reset (Opcional)
    print(f"\n{YELLOW}Deseja resetar o Banco de Dados antes de começar? (Apaga TUDO){RESET}")
    try:
        resp = input("Digite 'sim' para resetar ou ENTER para apenas atualizar: ").lower().strip()
    except EOFError:
        resp = ""
    
    if resp in ['sim', 's', 'yes', 'y']:
        run_step("Reset DB", "clean_santander_full_db.py", True)
    
    # 3. Execução do Pipeline
    total_start = time.time()
    success_count = 0
    
    for name, script, critical in PIPELINE_STEPS:
        if run_step(name, script, critical):
            success_count += 1
            
    # 4. Resumo Final
    total_elapsed = time.time() - total_start
    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"{GREEN}>>> PIPELINE FINALIZADO COM SUCESSO!{RESET}")
    print(f"Etapas concluídas: {success_count}/{len(PIPELINE_STEPS)}")
    print(f"Tempo Total: {total_elapsed / 60:.1f} minutos")
    print(f"{BOLD}{'='*60}{RESET}")

if __name__ == "__main__":
    main()