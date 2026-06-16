"""
Scrapy 扩展
- StatsExtension: 爬取统计汇总 + 日志输出
"""
import logging

from scrapy import signals
from scrapy.exceptions import NotConfigured

logger = logging.getLogger(__name__)


class StatsExtension:
    """
    爬虫统计扩展
    - 启动时打印配置摘要
    - 定时输出采集进度
    - 关闭时打印最终统计
    """

    def __init__(self, stats):
        self.stats = stats

    @classmethod
    def from_crawler(cls, crawler):
        ext = cls(crawler.stats)
        crawler.signals.connect(ext.spider_opened, signals.spider_opened)
        crawler.signals.connect(ext.spider_closed, signals.spider_closed)
        return ext

    def spider_opened(self, spider):
        logger.info("=" * 60)
        logger.info(f"爬虫启动: {spider.name}")
        logger.info(f"目标URL数: {len(spider.start_urls)}")
        logger.info(
            f"Selenium: {'启用' if getattr(spider, 'use_selenium', False) else '关闭'}"
        )
        logger.info("=" * 60)

    def spider_closed(self, spider, reason):
        stats = self.stats.get_stats()
        logger.info("=" * 60)
        logger.info("采集结束 — 统计摘要:")
        logger.info(f"  关闭原因: {reason}")
        logger.info(f"  总请求数: {stats.get('downloader/request_count', 0)}")
        logger.info(f"  成功响应: {stats.get('downloader/response_count', 0)}")
        logger.info(f"  响应200: {stats.get('downloader/response_status_count/200', 0)}")
        logger.info(f"  采集条目: {stats.get('item_scraped_count', 0)}")
        logger.info(f"  丢弃条目: {stats.get('item_dropped_count', 0)}")
        logger.info(f"  异常数量: {stats.get('downloader/exception_count', 0)}")
        logger.info(f"  重试次数: {stats.get('retry/max_reached', 0)}")
        logger.info("=" * 60)

        # 如果有错误信息，汇总输出
        error_count = stats.get("log_count/ERROR", 0)
        if error_count:
            logger.warning(f"采集过程中共出现 {error_count} 条错误，请检查日志")
