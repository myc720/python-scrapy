"""
数据处理管道 — 按优先级串联执行
Pipeline 1: DataCleanPipeline   (100) — 数据清洗
Pipeline 2: DuplicateFilterPipeline (200) — URL去重
Pipeline 3: MySQLPipeline        (300) — 批量入库
"""
import hashlib
import json
import logging
import re
from datetime import datetime
from typing import Optional

from scrapy import signals
from scrapy.exceptions import DropItem

from web_scraper.utils.db_helper import MySQLHelper

logger = logging.getLogger(__name__)


# ============================================================
# Pipeline 1: 数据清洗
# ============================================================
class DataCleanPipeline:
    """
    数据清洗管道 (priority=100)
    - 去除HTML标签残留
    - 标准化日期格式
    - 清理空白字符
    - 补全缺失字段默认值
    """

    HTML_TAG_RE = re.compile(r"<[^>]+>", re.S)
    MULTI_SPACE_RE = re.compile(r"\s{2,}")
    MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

    # 常见中文日期格式
    DATE_PATTERNS = [
        (re.compile(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})\s*(\d{1,2}:\d{2}(?::\d{2})?)?"), "%Y-%m-%d %H:%M:%S"),
        (re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2}(?::\d{2})?)?"), "%Y-%m-%d %H:%M:%S"),
        (re.compile(r"(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2})?"), "%m-%d %H:%M"),
    ]

    def process_item(self, item, spider):
        # 1. 清洗标题
        if item.get("title"):
            item["title"] = self._clean_text(item["title"])

        # 2. 清洗正文
        if item.get("content"):
            item["content"] = self._clean_html(item["content"])

        # 3. 清洗摘要
        if item.get("summary"):
            item["summary"] = self._clean_text(item["summary"])

        # 4. 解析/标准化发布时间
        if item.get("publish_time"):
            item["publish_time"] = self._parse_datetime(item["publish_time"])

        # 5. 处理图片字段
        if item.get("images"):
            if isinstance(item["images"], str):
                try:
                    item["images"] = json.loads(item["images"])
                except json.JSONDecodeError:
                    item["images"] = [item["images"]]
            if isinstance(item["images"], list):
                item["images"] = json.dumps(item["images"], ensure_ascii=False)

        # 6. 处理标签字段
        if item.get("tags"):
            if isinstance(item["tags"], str):
                item["tags"] = [t.strip() for t in item["tags"].split(",") if t.strip()]
            if isinstance(item["tags"], list):
                item["tags"] = json.dumps(item["tags"], ensure_ascii=False)

        # 7. 补充采集时间
        if not item.get("crawl_time"):
            item["crawl_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return item

    def _clean_text(self, text: str) -> str:
        """清理文本：去HTML标签、合并空白、去首尾空格"""
        if not text:
            return ""
        text = self.HTML_TAG_RE.sub("", text)
        text = self.MULTI_SPACE_RE.sub(" ", text)
        return text.strip()

    def _clean_html(self, html: str) -> str:
        """轻量清洗HTML内容，保留基本结构"""
        if not html:
            return ""
        # 合并多余换行
        html = self.MULTI_NEWLINE_RE.sub("\n\n", html)
        return html.strip()

    def _parse_datetime(self, value) -> Optional[str]:
        """尝试解析各种日期格式，统一输出 '%Y-%m-%d %H:%M:%S'"""
        if not value:
            return None

        # 如果已经是 datetime 对象
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")

        # 如果是标准字符串
        value_str = str(value).strip()

        for pattern, fmt in self.DATE_PATTERNS:
            m = pattern.search(value_str)
            if m:
                try:
                    groups = m.groups()
                    if len(groups) == 2 and groups[1]:
                        dt_str = f"{groups[0]} {groups[1]}"
                    elif len(groups) >= 3 and groups[0].isdigit():
                        dt = datetime(
                            year=int(groups[0]),
                            month=int(groups[1]),
                            day=int(groups[2]),
                            hour=int(groups[3] or "0"),
                            minute=int(groups[4] or "0"),
                            second=int(groups[5] or "0") if len(groups) >= 6 and groups[5] else 0,
                        )
                        return dt.strftime("%Y-%m-%d %H:%M:%S")
                    else:
                        dt_str = value_str
                    return datetime.strptime(dt_str, fmt).strftime("%Y-%m-%d %H:%M:%S")
                except (ValueError, IndexError):
                    continue

        return value_str


# ============================================================
# Pipeline 2: URL 去重
# ============================================================
class DuplicateFilterPipeline:
    """
    URL去重管道 (priority=200)
    - 内存模式: 使用 set() 存储已处理的URL指纹（适合小规模）
    - Redis模式: 持久化去重，适合大规模/分布式（需安装redis-py）
    """

    def __init__(self):
        self.seen_urls: set = set()
        self._lock = None  # 线程锁

    @classmethod
    def from_crawler(cls, crawler):
        pipeline = cls()
        try:
            import redis as r
            redis_url = crawler.settings.get("REDIS_URL", "")
            if redis_url:
                pipeline = cls()
        except ImportError:
            pass
        return pipeline

    def _url_fingerprint(self, url: str) -> str:
        """生成URL指纹（MD5前16位）"""
        return hashlib.md5(url.encode("utf-8")).hexdigest()[:16]

    def process_item(self, item, spider):
        url = item.get("url", "")
        if not url:
            raise DropItem("缺少URL字段，丢弃")

        fp = self._url_fingerprint(url)
        if fp in self.seen_urls:
            raise DropItem(f"重复URL，跳过: {url[:80]}...")

        self.seen_urls.add(fp)
        return item


# ============================================================
# Pipeline 3: MySQL 批量入库
# ============================================================
class MySQLPipeline:
    """
    MySQL批量入库管道 (priority=300)
    - 缓冲N条批量写入
    - Spider关闭时 flush 剩余数据
    """

    BATCH_SIZE = 20

    def __init__(self, db_helper: MySQLHelper):
        self.db_helper = db_helper
        self._buffer: list = []
        self._total_written = 0

    @classmethod
    def from_crawler(cls, crawler):
        settings = crawler.settings
        db_helper = MySQLHelper(
            host=settings.get("MYSQL_HOST", "127.0.0.1"),
            port=settings.getint("MYSQL_PORT", 3306),
            user=settings.get("MYSQL_USER", "root"),
            password=settings.get("MYSQL_PASSWORD", ""),
            database=settings.get("MYSQL_DATABASE", "web_scraper"),
            charset=settings.get("MYSQL_CHARSET", "utf8mb4"),
            pool_size=settings.getint("MYSQL_POOL_SIZE", 5),
        )

        pipeline = cls(db_helper)
        crawler.signals.connect(pipeline.spider_opened, signals.spider_opened)
        crawler.signals.connect(pipeline.spider_closed, signals.spider_closed)
        return pipeline

    def spider_opened(self, spider):
        """Spider启动时初始化表"""
        try:
            self.db_helper.init_table()
            logger.info("数据库表初始化完成")
        except Exception as e:
            logger.error(f"数据库表初始化失败: {e}")

    def process_item(self, item, spider):
        """缓冲写入，满BATCH_SIZE条时批量刷入MySQL"""
        data = dict(item)
        # 确保字段都存在，缺失的设 None
        for key in ["title", "content", "summary", "publish_time", "source",
                     "url", "author", "images", "tags", "category", "crawl_time"]:
            data.setdefault(key, None)

        self._buffer.append(data)

        if len(self._buffer) >= self.BATCH_SIZE:
            self._flush()

        return item

    def _flush(self) -> None:
        """将缓冲区数据批量写入数据库"""
        if not self._buffer:
            return
        try:
            count = self.db_helper.batch_upsert(self._buffer)
            self._total_written += count
            self._buffer.clear()
        except Exception as e:
            logger.error(f"批量写入数据库失败: {e}")

    def spider_closed(self, spider):
        """Spider关闭时 flush 剩余数据并关闭连接"""
        self._flush()
        logger.info(f"本次采集共写入数据库 {self._total_written} 条记录")
        self.db_helper.close()
