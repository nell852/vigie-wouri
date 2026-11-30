# Scrapy settings for wouri_scraper project
#
# For simplicity, this file contains only settings considered important or
# commonly used. You can find more settings consulting the documentation:
#
#     https://docs.scrapy.org/en/latest/topics/settings.html
#     https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
#     https://docs.scrapy.org/en/latest/topics/spider-middleware.html

import os
from pathlib import Path

from dotenv import load_dotenv

# Racine du dépôt (vigie-wouri/) :
# settings.py est dans vigie-wouri/wouri_scraper/wouri_scraper/
RACINE = Path(__file__).resolve().parents[2]

load_dotenv(RACINE / ".env")  # lit le fichier .env (absent du dépôt Git)

BOT_NAME = "wouri_scraper"

SPIDER_MODULES = ["wouri_scraper.spiders"]
NEWSPIDER_MODULE = "wouri_scraper.spiders"

ADDONS = {}

# --- Paramètres propres au projet (tout vient du .env, rien en dur) ---
GROUPE = os.getenv("WOURI_GROUPE", "G00")
BASE_URL = os.getenv("WOURI_BASE_URL", "http://127.0.0.1:8000")
CONTACT_EMAIL = os.getenv("VIGIE_COURRIEL") or os.getenv("CONTACT_EMAIL", "")

# Base de la Vigie : même dossier que l'orchestrateur (VIGIE_DOSSIER_DONNEES, ex. --base-vide ou WSL)
_db = Path(os.getenv("DB_PATH") or Path(os.getenv("VIGIE_DOSSIER_DONNEES") or "donnees") / "vigie.db")
DB_PATH = str(_db if _db.is_absolute() else RACINE / _db)


# Crawl responsibly by identifying yourself (and your website) on the user-agent
USER_AGENT = f"VigieWouri/1.0 (+{GROUPE}; {CONTACT_EMAIL})"

# Obey robots.txt rules
ROBOTSTXT_OBEY = True

# Concurrency and throttling settings
#CONCURRENT_REQUESTS = 16
CONCURRENT_REQUESTS_PER_DOMAIN = 1
# À aligner sur le Crawl-delay du robots.txt (variable CRAWL_DELAY du .env)
DOWNLOAD_DELAY = float(os.getenv("CRAWL_DELAY", "1"))

# Les réponses 429 sont gérées par notre RetryAfterMiddleware (pas par le Retry standard)
RETRY_HTTP_CODES = [500, 502, 504, 408]

# Disable cookies (enabled by default)
#COOKIES_ENABLED = False

# Disable Telnet Console (enabled by default)
#TELNETCONSOLE_ENABLED = False

# Override the default request headers:
#DEFAULT_REQUEST_HEADERS = {
#    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
#    "Accept-Language": "en",
#}

# Enable or disable spider middlewares
# See https://docs.scrapy.org/en/latest/topics/spider-middleware.html
#SPIDER_MIDDLEWARES = {
#    "wouri_scraper.middlewares.WouriScraperSpiderMiddleware": 543,
#}

# Enable or disable downloader middlewares
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
DOWNLOADER_MIDDLEWARES = {
    "wouri_scraper.middlewares.RetryAfterMiddleware": 540,
    # 950 = juste avant l'envoi : chaque requête réellement envoyée est écrite dans la table requetes
    "wouri_scraper.entrepot.JournalRequetesMiddleware": 950,
}

# Enable or disable extensions
# See https://docs.scrapy.org/en/latest/topics/extensions.html
#EXTENSIONS = {
#    "scrapy.extensions.telnet.TelnetConsole": None,
#}

# Configure item pipelines
# See https://docs.scrapy.org/en/latest/topics/item-pipeline.html
ITEM_PIPELINES = {
    "wouri_scraper.pipelines.ValidationPipeline": 100,
    "wouri_scraper.pipelines.SQLitePipeline": 200,
}

# Enable and configure the AutoThrottle extension (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/autothrottle.html
#AUTOTHROTTLE_ENABLED = True
# The initial download delay
#AUTOTHROTTLE_START_DELAY = 5
# The maximum download delay to be set in case of high latencies
#AUTOTHROTTLE_MAX_DELAY = 60
# The average number of requests Scrapy should be sending in parallel to
# each remote server
#AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0
# Enable showing throttling stats for every response received:
#AUTOTHROTTLE_DEBUG = False

# Enable and configure HTTP caching (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html#httpcache-middleware-settings
#HTTPCACHE_ENABLED = True
#HTTPCACHE_EXPIRATION_SECS = 0
#HTTPCACHE_DIR = "httpcache"
#HTTPCACHE_IGNORE_HTTP_CODES = []
#HTTPCACHE_STORAGE = "scrapy.extensions.httpcache.FilesystemCacheStorage"

# Set settings whose default value is deprecated to a future-proof value
DOWNLOADER_MIDDLEWARE_RESPONSE_EXCEPTIONS = True
FEED_EXPORT_ENCODING = "utf-8"
FEED_MODE = "create"