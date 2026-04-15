import os
import json
import time
import requests
from urllib.parse import urljoin, urlparse, parse_qs
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

# URLs do Santander
URLS = [
    "https://www.santander.com.br/analise-economica/destaques-semanais-e-projecoes-macroeconomicas",
    "https://www.santander.com.br/analise-economica/projecoes-macroeconomicas/anos-anteriores"
]
OUTPUT_DIR = "data/santander_pdfs"

# Cores
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"

def setup_driver():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36")
    
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)

def download_file(url, filepath):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        # Verifica se a URL tem esquema (https://), se não tiver, adiciona
        if not url.startswith('http'):
            url = 'https://' + url
            
        response = requests.get(url, headers=headers, stream=True, timeout=30)
        
        # Se for um redirecionamento ou erro 404, falha
        if response.status_code != 200:
            print(f"Erro HTTP {response.status_code} em {url}")
            return False

        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        return True
    except Exception as e:
        print(f"Erro ao baixar {url}: {e}")
        return False

def expand_sections(driver):
    """Clica nas setas para expandir conteúdo antigo"""
    print(f"{YELLOW}Procurando seções ocultas...{RESET}")
    try:
        arrows = driver.find_elements(By.CSS_SELECTOR, ".icon-arrow-a-down")
        if not arrows: return

        print(f"Expandindo {len(arrows)} seções...")
        for arrow in arrows:
            try:
                if arrow.is_displayed():
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", arrow)
                    time.sleep(0.5)
                    driver.execute_script("arguments[0].click();", arrow)
                    time.sleep(1)
            except: continue
        time.sleep(3)
    except: pass

def extract_real_pdf_url(href):
    """
    Decodifica a URL complexa do Santander.
    Entrada: .../pagina-intermediaria?linkredirect=cms.santander.com.br/.../arquivo.pdf|~insertqrcode=...
    Saída: https://cms.santander.com.br/.../arquivo.pdf
    """
    if not href: return None

    # Caso 1: Link direto (.pdf)
    if href.lower().endswith('.pdf'):
        return href

    # Caso 2: Link de redirecionamento (O problema relatado)
    if "linkredirect" in href:
        try:
            parsed = urlparse(href)
            query_params = parse_qs(parsed.query)
            
            # Pega o valor do parametro 'linkredirect'
            raw_url = query_params.get('linkredirect', [None])[0]
            
            if raw_url:
                # Remove o lixo do final (pipe | e configurações de qrcode)
                clean_url = raw_url.split('|')[0]
                
                # Garante protocolo https
                if not clean_url.startswith('http'):
                    clean_url = 'https://' + clean_url
                    
                # Verifica se o resultado final parece um PDF
                if clean_url.lower().endswith('.pdf'):
                    return clean_url
        except Exception as e:
            print(f"Erro ao decodificar link: {e}")
            
    return None

def main():
    print(f"{YELLOW}>>> Iniciando Crawler Santander (Correção de Redirecionamento){RESET}")
    
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    driver = setup_driver()
    metadata = []
    seen_urls = set()
    
    try:
        for url in URLS:
            print(f"\nAcessando: {url}")
            driver.get(url)
            time.sleep(5)
            expand_sections(driver)
            
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            links = soup.find_all('a', href=True)
            
            pdf_candidates = []
            
            for a in links:
                original_href = a['href']
                full_href = urljoin("https://www.santander.com.br", original_href)
                
                # --- Lógica de Extração Aprimorada ---
                real_pdf_url = extract_real_pdf_url(full_href)
                
                if real_pdf_url and real_pdf_url not in seen_urls:
                    # Tenta extrair título com precisão usando a classe do snippet
                    # Procura <span class="title"> ou <div class="contentDownload-title">
                    title_elem = a.find(class_="title") or a.find(class_="contentDownload-title")
                    
                    if title_elem:
                        titulo = title_elem.get_text(strip=True)
                    else:
                        # Fallback para texto do link ou do pai
                        titulo = a.get_text(strip=True)
                        if len(titulo) < 5:
                             parent = a.find_parent()
                             if parent:
                                 titulo = parent.get_text(" ", strip=True).replace("PDF", "").strip()

                    # Limpeza final do título
                    titulo = titulo.replace("Download", "").strip()
                    if not titulo: titulo = "Relatorio_Santander"
                    
                    pdf_candidates.append((titulo, real_pdf_url))
                    seen_urls.add(real_pdf_url)

            print(f"Encontrados {len(pdf_candidates)} PDFs válidos.")
            
            skipped_count = 0
            for titulo, link in pdf_candidates:
                safe_name = "".join([c for c in titulo if c.isalnum() or c in (' ','-','_')]).strip()
                safe_name = safe_name.replace(" ", "_")[:60]
                if not safe_name: safe_name = f"doc_{int(time.time())}"
                
                filename = f"{safe_name}.pdf"
                filepath = os.path.join(OUTPUT_DIR, filename)
                
                # Pula download se arquivo já existe e não está vazio
                if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                    skipped_count += 1
                    metadata.append({
                        "titulo": titulo, 
                        "filename": filename, 
                        "url": link, 
                        "origem": "Santander Análise Econômica"
                    })
                    continue

                print(f"Baixando: {filename}...")
                if download_file(link, filepath):
                    metadata.append({
                        "titulo": titulo, 
                        "filename": filename, 
                        "url": link, 
                        "origem": "Santander Análise Econômica"
                    })
                    time.sleep(0.5)

            if skipped_count > 0:
                print(f"{GREEN}>>> {skipped_count} arquivos pulados por já existirem no disco.{RESET}")

        with open(os.path.join(OUTPUT_DIR, "metadata.json"), "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
            
        print(f"\n{GREEN}>>> Sucesso! {len(metadata)} PDFs processados.{RESET}")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()