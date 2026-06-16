"""
MySQL 数据库操作工具
- 连接池管理（DBUtils）
- 自动建表
- 批量 upsert
"""
import logging
from typing import Optional

import pymysql
from dbutils.pooled_db import PooledDB

logger = logging.getLogger(__name__)

# 建表SQL
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS news_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    content LONGTEXT,
    summary VARCHAR(1000),
    publish_time DATETIME,
    source VARCHAR(200),
    url VARCHAR(500) NOT NULL,
    author VARCHAR(100),
    images JSON,
    tags JSON,
    category VARCHAR(100),
    crawl_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_url (url),
    INDEX idx_source (source),
    INDEX idx_publish_time (publish_time),
    INDEX idx_crawl_time (crawl_time),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

# 批量 upsert SQL
UPSERT_SQL = """
INSERT INTO news_data
    (title, content, summary, publish_time, source, url, author, images, tags, category, crawl_time)
VALUES
    (%(title)s, %(content)s, %(summary)s, %(publish_time)s, %(source)s, %(url)s,
     %(author)s, %(images)s, %(tags)s, %(category)s, %(crawl_time)s)
ON DUPLICATE KEY UPDATE
    title = VALUES(title),
    content = VALUES(content),
    summary = VALUES(summary),
    publish_time = VALUES(publish_time),
    author = VALUES(author),
    images = VALUES(images),
    tags = VALUES(tags),
    category = VALUES(category),
    updated_time = CURRENT_TIMESTAMP;
"""


class MySQLHelper:
    """MySQL 数据库操作助手"""

    def __init__(self, host: str = "127.0.0.1", port: int = 3306,
                 user: str = "root", password: str = "",
                 database: str = "web_scraper", charset: str = "utf8mb4",
                 pool_size: int = 5, max_overflow: int = 10):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
        self.charset = charset
        self._pool: Optional[PooledDB] = None
        self._pool_size = pool_size
        self._max_overflow = max_overflow

    @property
    def pool(self) -> PooledDB:
        """懒加载连接池"""
        if self._pool is None:
            self._pool = PooledDB(
                creator=pymysql,
                maxconnections=self._pool_size + self._max_overflow,
                mincached=self._pool_size,
                maxcached=self._pool_size,
                blocking=True,
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
                charset=self.charset,
                cursorclass=pymysql.cursors.DictCursor,
            )
        return self._pool

    def init_table(self) -> None:
        """初始化数据库表"""
        conn = self.pool.connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(CREATE_TABLE_SQL)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def batch_upsert(self, items: list[dict]) -> int:
        """
        批量 upsert 数据
        Args:
            items: 待写入的字典列表
        Returns:
            实际写入的行数
        """
        if not items:
            return 0

        conn = self.pool.connection()
        count = 0
        try:
            with conn.cursor() as cursor:
                for item in items:
                    try:
                        cursor.execute(UPSERT_SQL, item)
                        count += 1
                    except Exception as e:
                        logger.error(f"写入单条数据失败: {e}, url={item.get('url')}")
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
            logger.info(f"批量写入完成: {count}/{len(items)} 条")

        return count

    def url_exists(self, url: str) -> bool:
        """检查URL是否已存在（去重）"""
        conn = self.pool.connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(1) AS cnt FROM news_data WHERE url = %s", (url,)
                )
                result = cursor.fetchone()
                return result["cnt"] > 0
        finally:
            conn.close()

    def get_stats(self) -> dict:
        """获取采集统计数据"""
        conn = self.pool.connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) AS total FROM news_data")
                total = cursor.fetchone()["total"]

                cursor.execute(
                    "SELECT source, COUNT(*) AS cnt FROM news_data "
                    "GROUP BY source ORDER BY cnt DESC"
                )
                by_source = cursor.fetchall()

                cursor.execute(
                    "SELECT DATE(crawl_time) AS dt, COUNT(*) AS cnt "
                    "FROM news_data GROUP BY dt ORDER BY dt DESC LIMIT 7"
                )
                by_day = cursor.fetchall()

                return {
                    "total": total,
                    "by_source": by_source,
                    "by_day": by_day,
                }
        finally:
            conn.close()

    def close(self) -> None:
        """关闭连接池"""
        if self._pool is not None:
            self._pool.close()
            self._pool = None
