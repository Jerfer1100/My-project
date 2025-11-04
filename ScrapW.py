import os
import json
import time
import re
import logging
from datetime import datetime
from urllib.parse import urljoin, urlparse
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from PIL import Image
import io
import base64

# === Tambahan untuk API & Etika ===
import urllib.robotparser  # Untuk mengecek robots.txt
import wikipediaapi          # Untuk API Wikipedia
import arxiv                 # Untuk API arXiv
import kaggle                # Untuk API Kaggle (pastikan sudah 'pip install kaggle')

# Load environment variables di awal
load_dotenv()

class CompleteWebsiteScraper:
    def __init__(self, base_path="Database/Mentah/website", use_selenium=True):
        self.base_path = base_path
        self.use_selenium = use_selenium
        self.setup_logging()
        self.create_directories()
        self.setup_session()
        
        # Cache untuk robots.txt
        self.robot_parsers = {}
        
        if self.use_selenium:
            self.setup_selenium()
        
        # Setup API clients
        self.setup_api_clients()
    
    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('scraping.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def setup_session(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'MyPersonalScraperBot/1.0 (Contact: myemail@example.com)' # User-Agent yang Jelas
        })
    
    def setup_selenium(self):
        try:
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            
            self.driver = webdriver.Chrome(options=chrome_options)
            self.logger.info("Selenium WebDriver initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize Selenium: {e}")
            self.use_selenium = False
    
    def setup_api_clients(self):
        """Setup API clients untuk services yang butuh token"""
        
        # Reddit
        try:
            import praw
            if os.getenv('REDDIT_CLIENT_ID'):
                self.reddit = praw.Reddit(
                    client_id=os.getenv('REDDIT_CLIENT_ID'),
                    client_secret=os.getenv('REDDIT_CLIENT_SECRET'),
                    user_agent=os.getenv('REDDIT_USER_AGENT', 'my_scraper_v1.0')
                )
                self.logger.info("Reddit API client initialized")
        except ImportError:
            self.logger.warning("praw not installed, Reddit scraping disabled")
        except Exception as e:
            self.logger.error(f"Failed to initialize Reddit client: {e}")
        
        # Twitter
        try:
            import tweepy
            if os.getenv('TWITTER_API_KEY'):
                auth = tweepy.OAuthHandler(
                    os.getenv('TWITTER_API_KEY'),
                    os.getenv('TWITTER_API_SECRET_KEY')
                )
                auth.set_access_token(
                    os.getenv('TWITTER_ACCESS_TOKEN'),
                    os.getenv('TWITTER_ACCESS_TOKEN_SECRET')
                )
                self.twitter_api = tweepy.API(auth)
                self.logger.info("Twitter API client initialized")
        except ImportError:
            self.logger.warning("tweepy not installed, Twitter scraping disabled")
        except Exception as e:
            self.logger.error(f"Failed to initialize Twitter client: {e}")

        # Wikipedia
        self.logger.info("Initializing Wikipedia API client")
        self.wiki_wiki = wikipediaapi.Wikipedia(
            'MyPersonalAIScraper/1.0 (Contact: myemail@example.com)', 
            'en'
        )

        # Kaggle
        try:
            kaggle.api.authenticate()
            self.logger.info("Kaggle API client initialized")
            self.kaggle_api = kaggle.api
        except Exception as e:
            self.logger.error(f"Failed to initialize Kaggle client: {e}. Pastikan 'kaggle.json' ada di ~/.kaggle/")

    
    def create_directories(self):
        # ... (fungsi ini tidak berubah, biarkan apa adanya) ...
        directories = [
            "AI/creating/html", "AI/creating/screenshots", "AI/creating/text",
            "AI/training/html", "AI/training/screenshots", "AI/training/text",
            "Minecraft/bedrock/html", "Minecraft/bedrock/screenshots", "Minecraft/bedrock/text",
            "Minecraft/java/html", "Minecraft/java/screenshots", "Minecraft/java/text",
            "System/website/back end/html", "System/website/back end/screenshots", "System/website/back end/text",
            "System/website/front end/html", "System/website/front end/screenshots", "System/website/front end/text",
            "System/lainya/html", "System/lainya/screenshots", "System/lainya/text",
            "Trading/paltena/html", "Trading/paltena/screenshots", "Trading/paltena/text",
            "Trading/umum/html", "Trading/umum/screenshots", "Trading/umum/text",
            "Umum/novels/wtr-lab/html", "Umum/novels/wtr-lab/screenshots", "Umum/novels/wtr-lab/text",
            "Umum/wikipedia/html", "Umum/wikipedia/screenshots", "Umum/wikipedia/text"
        ]
        
        for directory in directories:
            path = os.path.join(self.base_path, directory)
            os.makedirs(path, exist_ok=True)
    
    # === FUNGSI BARU UNTUK ETIKA ===
    def can_fetch(self, url):
        """
        Cek apakah kita diizinkan men-scrape URL ini berdasarkan robots.txt
        """
        try:
            parsed_url = urlparse(url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
            robots_url = f"{base_url}/robots.txt"
            
            # Gunakan parser dari cache jika ada
            if base_url not in self.robot_parsers:
                rp = urllib.robotparser.RobotFileParser()
                rp.set_url(robots_url)
                rp.read()
                self.robot_parsers[base_url] = rp
                self.logger.info(f"Membaca {robots_url}")
            
            rp = self.robot_parsers[base_url]
            
            # Cek apakah user-agent kita diizinkan
            is_allowed = rp.can_fetch(self.session.headers['User-Agent'], url) 
            
            if not is_allowed:
                self.logger.warning(f"DILARANG oleh robots.txt: {url}")
                
            return is_allowed
        except Exception as e:
            self.logger.error(f"Gagal membaca robots.txt dari {base_url}: {e}")
            return False # Jika ragu, jangan scrape

    # === FUNGSI INI DIUBAH ===
    def scrape_url_complete(self, url, category, subcategory, filename=None):
        """
        Scrape URL lengkap: text, HTML, dan screenshot (JIKA DIIZINKAN)
        """
        
        # === PENGECEKAN ETIKA DITAMBAHKAN DI SINI ===
        if not self.can_fetch(url):
            self.logger.error(f"Scraping dilewati (dilarang robots.txt) untuk: {url}")
            return None
        # ==========================================

        if filename is None:
            domain = urlparse(url).netloc
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{domain}_{timestamp}"
        
        metadata = {
            "source_url": url,
            "scraped_at": datetime.now().isoformat(),
            "category": category,
            "subcategory": subcategory,
            "filename": filename
        }
        
        try:
            # Scrape dengan requests (text + HTML)
            text_content, html_content, links = self.scrape_with_requests(url)
            
            # Scrape dengan Selenium (screenshot + dynamic content)
            selenium_data = {}
            if self.use_selenium:
                selenium_data = self.scrape_with_selenium(url)
            
            # Gabungkan data
            complete_data = {
                "text": text_content,
                "html": html_content,
                "links": links,
                **selenium_data,
                "metadata": metadata
            }
            
            # Simpan semua format
            self.save_scrape_content(category, subcategory, filename, complete_data)
            
            return complete_data
            
        except Exception as e:
            self.logger.error(f"Error scraping {url}: {e}")
            return None
    
    def scrape_with_requests(self, url):
        # ... (fungsi ini tidak berubah, biarkan apa adanya) ...
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract text content
        for script in soup(["script", "style"]):
            script.decompose()
        
        text_content = self.clean_text(soup.get_text())
        html_content = str(soup.prettify()) if soup else ""
        
        # Extract semua links
        links = []
        for link in soup.find_all('a', href=True):
            absolute_url = urljoin(url, link['href'])
            links.append({
                "text": self.clean_text(link.get_text()),
                "url": absolute_url,
                "title": link.get('title', '')
            })
        
        # Extract images
        images = []
        for img in soup.find_all('img', src=True):
            absolute_src = urljoin(url, img['src'])
            images.append({
                "src": absolute_src,
                "alt": img.get('alt', ''),
                "title": img.get('title', '')
            })
        
        return text_content, html_content, {
            "hyperlinks": links,
            "images": images
        }
    
    def scrape_with_selenium(self, url):
        # ... (fungsi ini tidak berubah, biarkan apa adanya) ...
        if not hasattr(self, 'driver'):
            return {}
        
        try:
            self.driver.get(url)
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Take screenshot
            screenshot = self.driver.get_screenshot_as_png()
            
            # Get page source after JavaScript execution
            dynamic_html = self.driver.page_source
            
            # Extract additional dynamic content
            dynamic_links = []
            try:
                links_elements = self.driver.find_elements(By.TAG_NAME, "a")
                for link in links_elements:
                    try:
                        href = link.get_attribute('href')
                        if href:
                            dynamic_links.append({
                                "text": link.text,
                                "url": href,
                                "visible": link.is_displayed()
                            })
                    except:
                        continue
            except:
                pass
            
            return {
                "screenshot": base64.b64encode(screenshot).decode('utf-8'),
                "dynamic_html": dynamic_html,
                "dynamic_links": dynamic_links
            }
            
        except Exception as e:
            self.logger.error(f"Selenium error for {url}: {e}")
            return {}
    
    # === NAMA FUNGSI INI DIUBAH (dulu save_complete_content) ===
    def save_scrape_content(self, category, subcategory, filename, data):
        """Save semua jenis content hasil SCRAPING (text, HTML, screenshot, metadata)"""
        base_dir = os.path.join(self.base_path, category, subcategory)
        
        # Save text
        if data.get('text'):
            text_path = os.path.join(base_dir, 'text', f"{filename}.txt")
            with open(text_path, 'w', encoding='utf-8') as f:
                f.write(data['text'])
        
        # Save HTML
        if data.get('html'):
            html_path = os.path.join(base_dir, 'html', f"{filename}.html")
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(data['html'])
        
        # Save screenshot
        if data.get('screenshot'):
            screenshot_path = os.path.join(base_dir, 'screenshots', f"{filename}.png")
            screenshot_data = base64.b64decode(data['screenshot'])
            with open(screenshot_path, 'wb') as f:
                f.write(screenshot_data)
        
        # Save structured data
        structured_path = os.path.join(base_dir, f"{filename}_complete.json")
        with open(structured_path, 'w', encoding='utf-8') as f:
            # Hapus screenshot dari JSON untuk mengurangi ukuran file
            json_data = data.copy()
            if 'screenshot' in json_data:
                del json_data['screenshot']
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Saved scrape content: {structured_path}")

    # === FUNGSI BARU UNTUK MENYIMPAN HASIL API ===
    def save_api_content(self, category, subcategory, filename, text_content, json_data):
        """Save content hasil API (hanya text bersih dan JSON terstruktur)"""
        base_dir = os.path.join(self.base_path, category, subcategory)
        
        # Save text
        text_path = os.path.join(base_dir, 'text', f"{filename}.txt")
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(text_content)
            
        # Save structured data (JSON)
        # Disimpan di folder root kategori, bukan di 'html' atau 'screenshots'
        structured_path = os.path.join(base_dir, f"{filename}.json")
        with open(structured_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
            
        self.logger.info(f"Saved API content: {structured_path}")

    
    def clean_text(self, text):
        # ... (fungsi ini tidak berubah, biarkan apa adanya) ...
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'[^\w\s.,!?;:()\-@#$%&*+/=]', '', text)
        return text.strip()
    
    # ================================================
    # === FUNGSI-FUNGSI SCRAPING KATEGORI (DIUBAH) ===
    # ================================================

    # === FUNGSI BARU: Mengambil data arXiv via API ===
    def scrape_api_arxiv(self, query, category, subcategory, max_results=20):
        self.logger.info(f"Scraping arXiv API (Legal) untuk: '{query}'")
        try:
            search = arxiv.Search(
                query=query,
                max_results=max_results,
                sort_by=arxiv.SortCriterion.SubmittedDate
            )
            
            results = []
            text_summary = f"arXiv Search Results for: {query}\n\n"
            
            for r in search.results():
                result_data = {
                    "title": r.title,
                    "summary": r.summary,
                    "authors": [str(a) for a in r.authors],
                    "pdf_url": r.pdf_url,
                    "published_date": r.published.isoformat(),
                    "categories": r.categories
                }
                results.append(result_data)
                text_summary += f"Title: {r.title}\nSummary: {r.summary}\nURL: {r.pdf_url}\n\n"
            
            filename = f"arxiv_{query.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}"
            metadata = {
                "source": "arXiv API",
                "query": query,
                "scraped_at": datetime.now().isoformat(),
                "total_results": len(results)
            }
            json_data = {"metadata": metadata, "results": results}
            
            self.save_api_content(category, subcategory, filename, text_summary, json_data)
            
        except Exception as e:
            self.logger.error(f"Error scraping arXiv API: {e}")

    # === FUNGSI BARU: Mengambil data Kaggle via API ===
    def scrape_api_kaggle_datasets(self, query, category, subcategory, max_results=20):
        if not hasattr(self, 'kaggle_api'):
            self.logger.warning("Kaggle API not initialized. Skipping.")
            return

        self.logger.info(f"Scraping Kaggle API (Legal) untuk: '{query}'")
        try:
            datasets = self.kaggle_api.datasets_list(search=query, max_size=50000000) # max 50MB
            
            results = []
            text_summary = f"Kaggle Dataset Results for: {query}\n\n"
            
            for d in datasets[:max_results]:
                dataset_data = {
                    "title": d.title,
                    "id": d.id,
                    "url": f"https://www.kaggle.com/datasets/{d.ref}",
                    "total_bytes": d.totalBytes,
                    "owner": d.ownerName,
                    "vote_count": d.totalVotes,
                    "download_count": d.totalDownloads
                }
                results.append(dataset_data)
                text_summary += f"Title: {d.title}\nURL: {dataset_data['url']}\n\n"
            
            filename = f"kaggle_{query.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}"
            metadata = {
                "source": "Kaggle API",
                "query": query,
                "scraped_at": datetime.now().isoformat(),
                "total_results": len(results)
            }
            json_data = {"metadata": metadata, "results": results}
            
            self.save_api_content(category, subcategory, filename, text_summary, json_data)

        except Exception as e:
            self.logger.error(f"Error scraping Kaggle API: {e}")

    # === FUNGSI DIUBAH: Sekarang menggunakan API + Scraping Etis ===
    def scrape_ai_creating(self):
        """Scrape AI creation resources (API + Ethical Scraping)"""
        
        # 1. Gunakan API untuk arXiv (Legal)
        self.scrape_api_arxiv(query="machine learning model", category="AI", subcategory="creating")
        time.sleep(2)
        
        # 2. Gunakan API untuk Kaggle (Legal)
        self.scrape_api_kaggle_datasets(query="new ai models", category="AI", subcategory="creating")
        time.sleep(2)

        # 3. Scrape website lain (Etis, dengan cek robots.txt)
        sources_to_scrape = [
            "https://paperswithcode.com/",
            "https://towardsdatascience.com/",
            "https://ai.google/"
        ]
        
        for url in sources_to_scrape:
            self.logger.info(f"Scraping AI Creating (Web): {url}")
            # scrape_url_complete sekarang otomatis mengecek robots.txt
            self.scrape_url_complete(url, "AI", "creating")
            time.sleep(2) # Sopan
    
    # === FUNGSI DIUBAH: Sekarang menggunakan Scraping Etis ===
    def scrape_ai_training(self):
        """Scrape AI training resources (Ethical Scraping)"""
        sources = [
            "https://fast.ai/",
            "https://course.fast.ai/",
            "https://www.tensorflow.org/tutorials",
            "https://pytorch.org/tutorials/",
            "https://www.coursera.org/courses?query=ai"
        ]
        
        for url in sources:
            self.logger.info(f"Scraping AI Training: {url}")
            self.scrape_url_complete(url, "AI", "training")
            time.sleep(2)
    
    # === FUNGSI DIUBAH: Sekarang menggunakan Scraping Etis ===
    def scrape_minecraft_bedrock(self):
        sources = [
            "https://learn.microsoft.com/en-us/minecraft/",
            "https://bedrock.dev/",
            "https://docs.microsoft.com/en-us/minecraft/creator/",
            "https://www.minecraft.net/en-us/edition/bedrock"
        ]
        for url in sources:
            self.logger.info(f"Scraping Minecraft Bedrock: {url}")
            self.scrape_url_complete(url, "Minecraft", "bedrock")
            time.sleep(2)
    
    # === FUNGSI DIUBAH: Sekarang menggunakan Scraping Etis ===
    def scrape_minecraft_java(self):
        sources = [
            "https://forums.minecraftforge.net/",
            "https://www.spigotmc.org/",
            "https://www.curseforge.com/minecraft/mc-mods",
            "https://minecraft.fandom.com/wiki/Java_Edition"
        ]
        for url in sources:
            self.logger.info(f"Scraping Minecraft Java: {url}")
            self.scrape_url_complete(url, "Minecraft", "java")
            time.sleep(2)
    
    # === FUNGSI DIUBAH: Sekarang menggunakan Scraping Etis ===
    def scrape_system_backend(self):
        sources = [
            "https://stackoverflow.com/questions/tagged/backend",
            "https://dev.to/t/backend",
            "https://www.digitalocean.com/community/tutorials",
            "https://nodejs.org/en/docs/",
            "https://docs.djangoproject.com/"
        ]
        
        # Peringatan tentang Stack Overflow
        self.logger.warning("Stack Overflow memiliki API resmi. Menggunakan scraping HTML (meskipun etis) tidak ideal dan bisa diblokir.")
        
        for url in sources:
            self.logger.info(f"Scraping System Backend: {url}")
            self.scrape_url_complete(url, "System", "website/back end")
            time.sleep(2)
    
    # === FUNGSI DIUBAH: Sekarang menggunakan Scraping Etis ===
    def scrape_system_frontend(self):
        sources = [
            "https://css-tricks.com/",
            "https://frontendmasters.com/blog/",
            "https://dev.to/t/frontend",
            "https://reactjs.org/docs/getting-started.html",
            "https://vuejs.org/guide/"
        ]
        for url in sources:
            self.logger.info(f"Scraping System Frontend: {url}")
            self.scrape_url_complete(url, "System", "website/front end")
            time.sleep(2)
    
    # === FUNGSI TIDAK BERUBAH: Ini sudah legal (menggunakan API) ===
    def scrape_reddit_communities(self):
        """Scrape Reddit communities untuk berbagai kategori (LEGAL: PRAW API)"""
        if not hasattr(self, 'reddit'):
            self.logger.warning("Reddit client not available")
            return
        
        subreddits = {
            "AI": ["MachineLearning", "artificial", "learnmachinelearning"],
            "Minecraft": ["Minecraft", "admincraft", "MinecraftCommands"],
            "System": ["programming", "webdev", "learnprogramming"],
            "Trading": ["trading", "algotrading", "investing"]
        }
        
        for category, subs in subreddits.items():
            for sub in subs:
                try:
                    self.logger.info(f"Scraping Reddit r/{sub} (API)")
                    subreddit = self.reddit.subreddit(sub)
                    
                    posts_data = []
                    text_summary = f"Reddit r/{sub} - Top Posts\n\n"
                    
                    for post in subreddit.hot(limit=20):
                        post_data = {
                            "title": post.title,
                            "score": post.score,
                            "url": post.url,
                            "created_utc": post.created_utc,
                            "num_comments": post.num_comments,
                            "selftext": post.selftext[:1000] if post.selftext else "",
                            "author": str(post.author),
                            "subreddit": str(post.subreddit)
                        }
                        posts_data.append(post_data)
                        text_summary += f"Title: {post.title}\nURL: {post.url}\n\n"
                    
                    # Simpan data Reddit
                    filename = f"reddit_{sub}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    metadata = {
                        "source": f"reddit_r_{sub}",
                        "scraped_at": datetime.now().isoformat(),
                        "posts_count": len(posts_data)
                    }
                    json_data = {"metadata": metadata, "posts": posts_data}

                    # Gunakan save_api_content
                    self.save_api_content(category, "lainya", filename, text_summary, json_data)
                    time.sleep(2)
                    
                except Exception as e:
                    self.logger.error(f"Error scraping Reddit r/{sub}: {e}")
    
    # === FUNGSI DIUBAH TOTAL: Sekarang menggunakan API ===
    def scrape_wikipedia(self, topics=None):
        """Scrape Wikipedia secara LEGAL menggunakan API-nya"""
        self.logger.info("Scraping Wikipedia (via API)...")
        
        if topics is None:
            topics = [
                "Artificial_intelligence",
                "Machine_learning",
                "Computer_programming",
                "Web_development",
                "Trading",
                "Novel",
                "Minecraft"
            ]
        
        for topic in topics:
            page = self.wiki_wiki.page(topic)
            if not page.exists():
                self.logger.warning(f"Wikipedia topic '{topic}' tidak ditemukan.")
                continue
            
            self.logger.info(f"Mengambil data API untuk: {topic}")
            
            text_content = page.text # Teks bersih
            
            json_data = {
                "metadata": {
                    "source": "Wikipedia API",
                    "source_url": page.fullurl,
                    "scraped_at": datetime.now().isoformat(),
                    "category": "Umum",
                    "subcategory": "wikipedia",
                    "title": page.title,
                },
                "summary": page.summary,
                "links": [{"title": l, "url": page.links[l].fullurl} for l in page.links],
                "categories": [c for c in page.categories]
            }
            
            filename = f"wikipedia_{topic}"
            self.save_api_content("Umum", "wikipedia", filename, text_content, json_data)
            
            time.sleep(2)  # Sopan
    
    def scrape_custom_website(self, url, category, subcategory, custom_name=None):
        """Scrape website custom dengan kategori tertentu (Etis)"""
        self.logger.info(f"Scraping custom website: {url}")
        if custom_name:
            filename = custom_name
        else:
            domain = urlparse(url).netloc
            filename = f"custom_{domain}"
        
        # Otomatis akan cek robots.txt
        return self.scrape_url_complete(url, category, subcategory, filename)
    
    def run_complete_scraping(self):
        """Jalankan semua scraping"""
        self.logger.info("Starting complete website scraping (Ethical Mode)...")
        
        # AI Category (Mix API + Ethical Scrape)
        self.scrape_ai_creating()
        self.scrape_ai_training()
        
        # Minecraft Category (Ethical Scrape)
        self.scrape_minecraft_bedrock()
        self.scrape_minecraft_java()
        
        # System Category (Ethical Scrape)
        self.scrape_system_backend()
        self.scrape_system_frontend()
        
        # Umum Category (API)
        self.scrape_wikipedia()
        
        # Social Media (API)
        self.scrape_reddit_communities()
        
        # Custom websites (Contoh, sekarang akan cek robots.txt)
        # self.scrape_custom_website("https://paltena.com", "Trading", "paltena", "paltena_main")
        # self.scrape_custom_website("https://wtr-lab.com", "Umum", "novels/wtr-lab", "wtr_lab_main")
        
        self.logger.info("Complete scraping finished!")
    
    def close(self):
        """Cleanup resources"""
        if hasattr(self, 'driver'):
            self.driver.quit()
        self.session.close()

# Contoh penggunaan
if __name__ == "__main__":
    # Pastikan .env dimuat untuk mengambil API keys
    load_dotenv()
    
    # Initialize scraper dengan Selenium
    scraper = CompleteWebsiteScraper(use_selenium=True)
    
    try:
        # Jalankan semua scraping
        scraper.run_complete_scraping()
        
    finally:
        scraper.close()