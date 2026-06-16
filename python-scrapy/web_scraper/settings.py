"""
Scrapy 全局配置文件
"""
import os
from datetime import datetime

# ============================================================
# 项目信息
# ============================================================
BOT_NAME = "web_scraper"
SPIDER_MODULES = ["web_scraper.spiders"]
NEWSPIDER_MODULE = "web_scraper.spiders"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# ============================================================
# 爬取行为
# ============================================================
ROBOTSTXT_OBEY = False                    # 新闻采集建议关闭，避免限制
CONCURRENT_REQUESTS = 8                   # 并发请求数
CONCURRENT_REQUESTS_PER_DOMAIN = 4        # 每域名并发数
CONCURRENT_REQUESTS_PER_IP = 0            # 不限IP并发

# 下载延迟（与 RandomDelayMiddleware 配合）
DOWNLOAD_DELAY = 2                        # 基础延迟 (秒)
RANDOM_DELAY_MIN = 1.0                    # 最小随机延迟
RANDOM_DELAY_MAX = 5.0                    # 最大随机延迟
RANDOMIZE_DOWNLOAD_DELAY = True

# 超时
DOWNLOAD_TIMEOUT = 30

# 重试
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [429, 500, 502, 503, 504, 403, 408]

# 自动限速（AutoThrottle）
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 2
AUTOTHROTTLE_MAX_DELAY = 10
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0

# ============================================================
# Cookie / 会话
# ============================================================
COOKIES_ENABLED = True
COOKIES_DEBUG = False

# ============================================================
# 中间件
# ============================================================
DOWNLOADER_MIDDLEWARES = {
    "web_scraper.middlewares.RandomUserAgentMiddleware": 400,
    "web_scraper.middlewares.RandomDelayMiddleware": 410,
    "web_scraper.middlewares.RetryMiddleware": 500,
    "web_scraper.middlewares.SeleniumMiddleware": 600,
}

# ============================================================
# 管道
# ============================================================
ITEM_PIPELINES = {
    "web_scraper.pipelines.DataCleanPipeline": 100,
    "web_scraper.pipelines.DuplicateFilterPipeline": 200,
    "web_scraper.pipelines.MySQLPipeline": 300,
}

# ============================================================
# 扩展
# ============================================================
EXTENSIONS = {
    "web_scraper.extensions.StatsExtension": 500,
}

# ============================================================
# MySQL 数据库配置（可按环境变量覆盖）
# ============================================================
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "web_scraper")
MYSQL_CHARSET = "utf8mb4"
MYSQL_POOL_SIZE = 5

# ============================================================
# 日志
# ============================================================
LOG_ENABLED = True
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"
LOG_DATEFORMAT = "%Y-%m-%d %H:%M:%S"

# 同时输出到文件
LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(
    LOG_DIR,
    f"scrapy_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
)

# ============================================================
# 其他
# ============================================================
# 默认请求头
DEFAULT_REQUEST_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Cache-Control": "max-age=0",
}

# 编码
FEED_EXPORT_ENCODING = "utf-8"

# 深度优先（适合新闻站 — 优先采集列表页中的文章）
DEPTH_PRIORITY = 1
SCHEDULER_DISK_QUEUE = "scrapy.squeues.PickleFifoDiskQueue"
SCHEDULER_MEMORY_QUEUE = "scrapy.squeues.FifoMemoryQueue"

# 关闭时的处理
CLOSESPIDER_TIMEOUT = 0                  # 不限时
CLOSESPIDER_ITEMCOUNT = 0                # 不限量
CLOSESPIDER_PAGECOUNT = 0                # 不限页数
CLOSESPIDER_ERRORCOUNT = 50              # 错误超过50条自动停止

# Telnet 调试（生产环境建议关闭）
TELNETCONSOLE_ENABLED = False
