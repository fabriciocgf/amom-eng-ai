import feedparser
import json
import os
import time
import math
import random
import dateparser
from datetime import datetime, timedelta
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup

# Selenium Imports
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

# --- CONFIGURAÇÕES ---
OUTPUT_FILE = "data/noticias_externas_full.json"
DAYS_HISTORY = 760     
INTERVALO_DIAS = 30    

# PERFORMANCE
# Define quantos navegadores simultâneos. 
# 4 é seguro para 8GB/16GB RAM. Se tiver servidor potente, aumente.
NUM_WORKERS = 5

# Fontes
FONTES = [
    # {"nome": "CNN Brasil Business", "query": "site:cnnbrasil.com.br/economia"},
    {"nome": "InfoMoney", "query": "site:infomoney.com.br (economia OR politica)"},
    {"nome": "Valor Econômico", "query": "site:valor.globo.com/brasil"},
    # {"nome": "Agência Brasil", "query": "site:agenciabrasil.ebc.com.br/economia"},
]

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RED = "\033[91m"
CYAN = "\033[96m"
RESET = "\033[0m"

# ==============================================================================
#  LÓGICA DE EXTRAÇÃO (USANDO BEAUTIFULSOUP NO HTML DO SELENIUM)
# ==============================================================================

def limpar_infomoney(html):
    """Lógica de extração InfoMoney baseada no HTML carregado pelo Selenium"""
    try:
        soup = BeautifulSoup(html, 'html.parser')
        article = soup.find('article', class_='im-article')
        if not article: return None

        # Remove Ads e Lixo
        for tag in article.find_all(attrs={"data-ds-component": "ad"}): tag.decompose()
        for tag in article.find_all(class_='im-cta'): tag.decompose()
        for tag in article.find_all(class_='cta-middle'): tag.decompose()
        for tag in article.find_all('iframe'): tag.decompose()

        return article.get_text(separator='\n\n', strip=True)
    except: return None

def limpar_valor(html):
    """Lógica de extração Valor Econômico"""
    try:
        soup = BeautifulSoup(html, 'html.parser')
        
        # Tentativa 1: Meta Tag (Geralmente perfeita no Valor)
        meta = soup.find('meta', itemprop='articleBody')
        if meta and meta.get('content'):
            return meta['content']

        # Tentativa 2: Parágrafos manuais (Caso meta tag falhe)
        text_parts = []
        # O Valor usa divs com classe mc-column content-text
        for col in soup.find_all('div', class_='content-text'):
            p = col.find('p', class_='content-text__container')
            if p: text_parts.append(p.get_text(strip=True))
            
        return "\n\n".join(text_parts) if text_parts else None
    except: return None

# ==============================================================================
#  SELENIUM SETUP & WORKER
# ==============================================================================

def setup_driver():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--blink-settings=imagesEnabled=false") 
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36")
    # 'eager': carrega DOM mas não espera imagens/css pesados terminarem
    options.page_load_strategy = 'eager' 
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)

def worker_process_batch(lista_noticias, worker_id):
    """
    Worker Unificado:
    1. Abre Navegador.
    2. Resolve Redirect do Google.
    3. Já extrai o texto (Enrichment) na mesma sessão.
    """
    if not lista_noticias: return []

    print(f"{YELLOW}[Worker {worker_id}] Processando {len(lista_noticias)} itens...{RESET}")
    driver = setup_driver()
    driver.set_page_load_timeout(20) # Timeout generoso para sites lentos
    
    resultados = []
    enriquecidos_count = 0
    
    try:
        for i, noticia in enumerate(lista_noticias):
            url_original = noticia['url']
            
            # --- PASSO 1: NAVEGAÇÃO & RESOLUÇÃO ---
            if "news.google.com" in url_original:
                try:
                    driver.get(url_original)
                    
                    # Loop de espera para sair do domínio google
                    for _ in range(12): # Max 6 segundos
                        current = driver.current_url
                        if "news.google.com" not in current and "consent.google" not in current:
                            noticia['url'] = current
                            break
                        time.sleep(0.5)
                except Exception as e:
                    # Se der timeout, pula para o próximo (site fora do ar)
                    # print(f"[Worker {worker_id}] Erro load: {e}")
                    continue
            else:
                # Se não for link google, apenas navega para pegar o texto
                try:
                    driver.get(url_original)
                except: continue

            # --- PASSO 2: ENRIQUECIMENTO (EXTRAÇÃO) ---
            # Agora que estamos na página final, extraímos o texto
            final_url = driver.current_url
            page_source = driver.page_source
            texto_full = None
            
            if "infomoney.com.br" in final_url:
                texto_full = limpar_infomoney(page_source)
            
            elif "valor.globo.com" in final_url:
                texto_full = limpar_valor(page_source)
            
            # Se conseguiu extrair, salva
            if texto_full and len(texto_full) > 200:
                noticia['resumo'] = texto_full # Substitui resumo curto
                noticia['conteudo_full'] = True
                enriquecidos_count += 1
            else:
                noticia['conteudo_full'] = False

            resultados.append(noticia)
            
            # Log de progresso a cada 10 itens
            if (i+1) % 10 == 0:
                print(f"[Worker {worker_id}] Progresso: {i+1}/{len(lista_noticias)}")

    finally:
        driver.quit()
        print(f"{GREEN}[Worker {worker_id}] Finalizado. Enriquecidos: {enriquecidos_count}{RESET}")
        
    return resultados

# ==============================================================================
#  FUNÇÕES AUXILIARES RSS
# ==============================================================================

def construir_url_rss(query, inicio, fim):
    q = f"{query} after:{inicio} before:{fim}"
    return f"https://news.google.com/rss/search?q={quote(q)}&hl=pt-BR&gl=BR&ceid=BR:pt-419"

def gerar_janelas_tempo():
    hoje = datetime.now()
    janelas = []
    for i in range(0, DAYS_HISTORY, INTERVALO_DIAS):
        fim = (hoje - timedelta(days=i)).strftime("%Y-%m-%d")
        inicio = (hoje - timedelta(days=i+INTERVALO_DIAS)).strftime("%Y-%m-%d")
        janelas.append((inicio, fim))
    return janelas

# ==============================================================================
#  EXECUÇÃO PRINCIPAL
# ==============================================================================

def main():
    print(f"{YELLOW}>>> PIPELINE UNIFICADO SELENIUM (Coleta -> Resolução -> Enriquecimento){RESET}")
    if not os.path.exists("data"): os.makedirs("data")

    # --- FASE 1: COLETA RSS (Segura contra 503) ---
    print(f"\n{BLUE}>>> FASE 1: Coletando RSS (Histórico: {DAYS_HISTORY} dias){RESET}")
    
    todas_noticias = []
    urls_vistas = set()
    janelas = gerar_janelas_tempo()
    
    # Usamos um driver único aqui para coletar os RSS
    driver_rss = setup_driver()
    
    try:
        for fonte in FONTES:
            print(f"\n{CYAN}Fonte: {fonte['nome']}{RESET}")
            total_fonte = 0
            
            for inicio, fim in janelas:
                url = construir_url_rss(fonte['query'], inicio, fim)
                print(f"  > [{inicio} a {fim}]", end=" ", flush=True)
                
                try:
                    driver_rss.get(url)
                    
                    if "Sorry" in driver_rss.title or "503" in driver_rss.page_source:
                        print(f"{RED}BLOQUEIO 503! Pausa de 60s...{RESET}")
                        time.sleep(60)
                        continue

                    feed = feedparser.parse(driver_rss.page_source)
                    
                    if not feed.entries:
                        print(f"{YELLOW}0 itens.{RESET}")
                        time.sleep(random.uniform(1, 2))
                        continue
                        
                    novos = 0
                    for entry in feed.entries:
                        if entry.link in urls_vistas: continue
                        
                        dt_str = fim
                        if 'published' in entry:
                            parsed = dateparser.parse(entry.published)
                            if parsed: dt_str = parsed.strftime("%Y-%m-%d")
                        
                        # Limpeza básica do título e resumo
                        resumo = entry.summary if 'summary' in entry else entry.title
                        resumo = resumo.replace('<b>', '').replace('</b>', '').replace('&nbsp;', ' ')
                        
                        todas_noticias.append({
                            "data": dt_str,
                            "titulo": entry.title.split(" - ")[0],
                            "resumo": resumo, # Será substituído na Fase 2
                            "url": entry.link,
                            "origem": f"RSS: {fonte['nome']}",
                            "conteudo_full": False
                        })
                        urls_vistas.add(entry.link)
                        novos += 1
                    
                    print(f"{GREEN}{novos} novos.{RESET}")
                    total_fonte += novos
                    time.sleep(random.uniform(2, 4)) 
                    
                except Exception as e:
                    print(f"{RED}Erro: {e}{RESET}")

    finally:
        driver_rss.quit()

    if not todas_noticias:
        print(f"{RED}Nenhuma notícia coletada.{RESET}")
        return

    # --- FASE 2: PROCESSAMENTO PARALELO (Resolução + Enriquecimento) ---
    print(f"\n{BLUE}>>> FASE 2: Processando {len(todas_noticias)} notícias em {NUM_WORKERS} Workers...{RESET}")
    print("Isso vai: 1. Resolver link do Google | 2. Baixar site real | 3. Extrair texto limpo")
    
    chunk_size = math.ceil(len(todas_noticias) / NUM_WORKERS)
    batches = [todas_noticias[i:i + chunk_size] for i in range(0, len(todas_noticias), chunk_size)]
    
    noticias_finais = []
    
    with ThreadPoolExecutor(max_workers=NUM_WORKERS) as executor:
        futures = [executor.submit(worker_process_batch, b, i+1) for i, b in enumerate(batches)]
        
        for f in as_completed(futures):
            noticias_finais.extend(f.result())

    # Estatísticas
    total_full = sum(1 for n in noticias_finais if n.get('conteudo_full'))
    
    # Salva
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(noticias_finais, f, indent=2, ensure_ascii=False)

    print(f"\n{GREEN}>>> PIPELINE CONCLUÍDO!{RESET}")
    print(f"Total Processado: {len(noticias_finais)}")
    print(f"Total Enriquecido (Texto Completo): {total_full}")
    print(f"Salvo em: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()