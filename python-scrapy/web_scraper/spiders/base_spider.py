"""
通用基础爬虫
- 支持 YAML 配置化抽取规则
- XPath / CSS 选择器
- 翻页逻辑
- Selenium 渲染开关
"""
import logging
from datetime import datetime
from typing import Optional

import scrapy
from scrapy import Request
from scrapy.http import Response

from web_scraper.items import NewsItem
from web_scraper.utils.selenium_driver import SeleniumDriverPool

logger = logging.getLogger(__name__)


class BaseNewsSpider(scrapy.Spider):
    """
    通用新闻资讯爬虫基类

    子类或YAML配置需提供:
    - name: 爬虫名称
    - start_urls: 起始URL列表
    - extraction_rules: 抽取规则字典

    extraction_rules 示例:
    {
        "article_links": "//div[@class='news-list']//a/@href",
        "title": "//h1[@class='title']/text()",
        "content": "//div[@class='content']//text()",
        "summary": "//div[@class='summary']/text()",
        "publish_time": "//span[@class='time']/text()",
        "author": "//span[@class='author']/text()",
        "category": "//div[@class='breadcrumb']/a[last()]/text()",
        "images": "//div[@class='content']//img/@src",
    }
    """

    name = "base_news"
    start_urls: list = []
    extraction_rules: dict = {}

    # Selenium 配置
    use_selenium: bool = False
    selenium_pool_size: int = 2

    # 翻页配置
    next_page_rule: Optional[str] = None   # XPath/CSS 选择下一页链接
    max_pages: int = 50

    # 域名限制
    allowed_domains: list = []

    custom_settings: dict = {}

    def __init__(self, config: dict = None, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # 从配置覆盖属性
        if config:
            self._apply_config(config)

        # Selenium 驱动池
        self.selenium_pool: Optional[SeleniumDriverPool] = None
        if self.use_selenium:
            self.selenium_pool = SeleniumDriverPool(
                pool_size=self.selenium_pool_size
            )

        # 计数器
        self._page_count = 0
        self._item_count = 0

    def _apply_config(self, config: dict) -> None:
        """从配置字典加载参数"""
        self.name = config.get("name", self.name)
        self.start_urls = config.get("start_urls", self.start_urls)
        self.allowed_domains = config.get("allowed_domains", self.allowed_domains)
        self.extraction_rules = config.get("extraction_rules", self.extraction_rules)
        self.use_selenium = config.get("use_selenium", self.use_selenium)
        self.selenium_pool_size = config.get("selenium_pool_size", self.selenium_pool_size)
        self.next_page_rule = config.get("next_page_rule", self.next_page_rule)
        self.max_pages = config.get("max_pages", self.max_pages)
        source = config.get("source", "")
        if source:
            self.source = source

    def start_requests(self):
        """生成初始请求"""
        for url in self.start_urls:
            yield Request(
                url=url,
                callback=self.parse_list,
                meta={"selenium": self.use_selenium},
                dont_filter=True,
            )

    def parse_list(self, response: Response):
        """
        解析列表页 — 提取文章链接并翻页
        子类可重写此方法
        """
        self._page_count += 1

        # 提取文章链接
        link_rule = self.extraction_rules.get("article_links", "")
        if not link_rule:
            logger.error("未配置 article_links 抽取规则")
            return

        links = self._extract(response, link_rule)
        logger.info(f"第 {self._page_count} 页，发现 {len(links)} 个文章链接")

        for link in links:
            yield response.follow(
                url=link,
                callback=self.parse_article,
                meta={"selenium": self.use_selenium},
            )

        # 翻页
        if self._page_count < self.max_pages and self.next_page_rule:
            next_url = self._extract_first(response, self.next_page_rule)
            if next_url:
                logger.info(f"翻页 → {next_url}")
                yield response.follow(
                    url=next_url,
                    callback=self.parse_list,
                    meta={"selenium": self.use_selenium},
                )

    def parse_article(self, response: Response):
        """
        解析文章详情页 — 按 extraction_rules 抽取字段
        """
        rules = self.extraction_rules
        item = NewsItem()

        item["url"] = response.url
        item["title"] = self._extract_first(response, rules.get("title", ""))
        item["content"] = self._extract_joined(response, rules.get("content", ""))
        item["summary"] = self._extract_first(response, rules.get("summary", ""))
        item["publish_time"] = self._extract_first(response, rules.get("publish_time", ""))
        item["author"] = self._extract_first(response, rules.get("author", ""))
        item["category"] = self._extract_first(response, rules.get("category", ""))
        item["images"] = self._extract(response, rules.get("images", ""))
        item["tags"] = self._extract(response, rules.get("tags", ""))
        item["crawl_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 来源
        source = getattr(self, "source", None) or rules.get("source", "")
        item["source"] = self._extract_first(response, source) if source else self.name

        self._item_count += 1
        if self._item_count % 20 == 0:
            logger.info(f"已采集 {self._item_count} 篇文章")

        yield item

    # ---- 抽取工具方法 ----

    def _extract(self, response, rule: str) -> list:
        """响应匹配规则返回字符串list"""
        if not rule:
            return []
        try:
            result = response.xpath(rule).getall() or response.css(rule).getall()
            return [r.strip() for r in result if r.strip()]
        except Exception as e:
            logger.debug(f"规则匹配异常: {rule} — {e}")
            return []

    def _extract_first(self, response, rule: str) -> str:
        """匹配并返回第一个结果"""
        if not rule:
            return ""
        try:
            result = response.xpath(rule).get() or response.css(rule).get()
            return result.strip() if result else ""
        except Exception:
            return ""

    def _extract_joined(self, response, rule: str, sep: str = "\n") -> str:
        """匹配多条结果并用分隔符拼接"""
        parts = self._extract(response, rule)
        return sep.join(parts) if parts else ""

    def closed(self, reason):
        """爬虫关闭时清理资源"""
        if self.selenium_pool:
            self.selenium_pool.destroy()
        logger.info(
            f"爬虫 [{self.name}] 已关闭，原因: {reason}，"
            f"翻页: {self._page_count}，采集: {self._item_count} 篇"
        )
