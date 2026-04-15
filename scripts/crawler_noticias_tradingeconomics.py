import time
import json
import os
import dateparser
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

# --- CONFIGURAÇÕES ---
TARGET_URL = "https://tradingeconomics.com/brazil/news"
STOP_DATE = datetime(2023, 1, 1)  # Data limite para voltar no tempo
OUTPUT_FILE = "./data/noticias_tradingeconomics.json"
MAX_CLICKS = 300  # Limite de segurança

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"

def setup_driver():
    """Configura o Chrome Headless"""
    chrome_options = Options()
    chrome_options.add_argument("--headless")  # Descomente para rodar sem ver o navegador
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")
    # User-agent para evitar bloqueio
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36")
    
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=chrome_options)

def parse_html_content(html_source):
    """
    Extrai notícias baseadas na estrutura HTML exata fornecida:
    Item: li.te-stream-item
    Título: .te-stream-title-div a
    Resumo: .te-stream-item-description
    Data: .te-stream-date
    """
    soup = BeautifulSoup(html_source, 'html.parser')
    news_items = []
    
    # Seleciona todos os itens da lista dentro da div #stream
    rows = soup.select("#stream li.te-stream-item")
        
    for row in rows:
        try:
            # 1. Título e Link
            title_tag = row.select_one(".te-stream-title-div a")
            if not title_tag: continue
            
            titulo = title_tag.get_text(strip=True)
            link = "https://tradingeconomics.com" + title_tag.get('href') if title_tag.get('href') else ""
            
            # 2. Resumo (Descrição) - Classe específica identificada no HTML
            desc_tag = row.select_one(".te-stream-item-description")
            resumo = desc_tag.get_text(strip=True) if desc_tag else ""
            
            # 3. Data
            date_tag = row.select_one(".te-stream-date")
            date_str = date_tag.get_text(strip=True) if date_tag else ""
            
            # 4. Parsing da data (Trata "25 hours ago", "2 days ago", etc)
            # O dateparser lida muito bem com essas strings relativas
            data_obj = dateparser.parse(date_str, settings={'DATE_ORDER': 'DMY', 'PREFER_DATES_FROM': 'past'})
            
            # Fallback de segurança se falhar o parse
            if not data_obj:
                # Tenta heurística simples se for "x minutes/hours ago"
                if 'ago' in date_str:
                    data_obj = datetime.now() 
                else:
                    continue

            news_items.append({
                "data": data_obj.strftime("%Y-%m-%d"),
                "data_obj": data_obj, # Temporário para controle do loop
                "titulo": titulo,
                "resumo": resumo,
                "url": link,
                "origem": "Trading Economics"
            })
            
        except Exception as e:
            # Pula itens quebrados silenciosamente
            continue
            
    return news_items

def main():
    print(f"{YELLOW}>>> Iniciando Crawler TradingEconomics (Parse Exato){RESET}")
    print(f"Alvo: {TARGET_URL}")
    print(f"Data Limite: {STOP_DATE.strftime('%d/%m/%Y')}")
    
    if not os.path.exists("data"):
        os.makedirs("data")
        
    driver = setup_driver()
    
    try:
        driver.get(TARGET_URL)
        print("Página carregada. Iniciando extração...")
        time.sleep(3)
        
        clicks = 0
        
        while clicks < MAX_CLICKS:
            try:
                # 1. Localizar o botão pelo ID 'stream-btn' (conforme seu HTML)
                btn = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.ID, "stream-btn"))
                )
                
                # Se o botão estiver oculto, acabou a lista
                if not btn.is_displayed():
                    print(f"{GREEN}Fim da lista (botão oculto).{RESET}")
                    break
                
                # 2. Scroll e Clique via JS (Mais seguro para inputs do tipo button)
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                time.sleep(0.5)
                driver.execute_script("arguments[0].click();", btn)
                
                clicks += 1
                if clicks % 5 == 0:
                    print(f"Carregando histórico... (Página {clicks})")
                
                # Pausa para carregar o conteúdo novo
                time.sleep(2.5)
                
                # 3. Verificação de Data (Otimização)
                # A cada 10 cliques, checa se já chegamos em 2020
                if clicks % 10 == 0:
                    news_temp = parse_html_content(driver.page_source)
                    if news_temp:
                        oldest = min([n['data_obj'] for n in news_temp])
                        print(f"Data mais antiga na tela: {YELLOW}{oldest.strftime('%d/%m/%Y')}{RESET}")
                        
                        if oldest < STOP_DATE:
                            print(f"{GREEN}>>> Data limite ({STOP_DATE.strftime('%d/%m/%Y')}) atingida!{RESET}")
                            break

            except Exception as e:
                print(f"{YELLOW}Botão 'More' não encontrado ou erro de clique: {e}{RESET}")
                break
        
        # --- FIM DO CRAWLER ---
        print("Processando dados finais...")
        final_news = parse_html_content(driver.page_source)
        
        # Filtragem Final
        clean_news = []
        seen = set()
        
        for n in final_news:
            # Chave única: Título + Data
            unique_key = f"{n['titulo']}_{n['data']}"
            
            if unique_key not in seen and n['data_obj'] >= STOP_DATE:
                seen.add(unique_key)
                del n['data_obj'] # Remove objeto não serializável
                clean_news.append(n)
        
        # Ordenar por data (mais recente primeiro)
        clean_news.sort(key=lambda x: x['data'], reverse=True)
        
        # Salvar
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(clean_news, f, indent=2, ensure_ascii=False)
            
        print(f"{GREEN}>>> Sucesso! {len(clean_news)} notícias extraídas em '{OUTPUT_FILE}'.{RESET}")

    except Exception as e:
        print(f"{RED}Erro Fatal: {e}{RESET}")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()