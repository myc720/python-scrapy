"""
Scrapy 中间件集合
- RandomUserAgentMiddleware: UA轮换
- RandomDelayMiddleware: 随机请求延迟
- SeleniumMiddleware: Selenium动态渲染
- RetryMiddleware: 自定义重试逻辑
"""
import logging
import random
import time
from urllib.parse import urlparse

from scrapy import signals
from scrapy.http import HtmlResponse
from twisted.internet.defer import inlineCallbacks

from web_scraper.utils.user_agents import get_random_desktop_ua

logger = logging.getLogger(__name__)


class RandomUserAgentMiddleware:
    """每次请求随机更换 User-Agent"""

    def process_request(self, request, spider):
        ua = get_random_desktop_ua()
        request.headers["User-Agent"] = ua
        return None


class RandomDelayMiddleware:
    """随机请求延迟 (1~5秒，模拟人类浏览行为)"""

    def __init__(self, min_delay: float = 1.0, max_delay: float = 5.0):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self._last_request_time = 0.0

    @classmethod
    def from_crawler(cls, crawler):
        settings = crawler.settings
        return cls(
            min_delay=settings.getfloat("RANDOM_DELAY_MIN", 1.0),
            max_delay=settings.getfloat("RANDOM_DELAY_MAX", 5.0),
        )

    def process_request(self, request, spider):
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self.min_delay:
            wait = random.uniform(self.min_delay, self.max_delay)
            time.sleep(wait)
        self._last_request_time = time.time()
        return None


class RetryMiddleware:
    """
    自定义重试中间件
    - 对 429 (限流) / 503 (服务不可用) / 403 (反爬拦截) 进行重试
    - 指数退避延迟
    """

    RETRY_HTTP_CODES = [429, 503, 403, 502, 504]
    MAX_RETRIES = 3
    BASE_DELAY = 5  # 基础退避秒数

    @classmethod
    def from_crawler(cls, crawler):
        return cls()

    def process_response(self, request, response, spider):
        if response.status in self.RETRY_HTTP_CODES:
            retries = request.meta.get("retry_times", 0)
            if retries < self.MAX_RETRIES:
                delay = self.BASE_DELAY * (2 ** retries) + random.uniform(0, 2)
                logger.warning(
                    f"重试请求 [{request.url}] — HTTP {response.status}，"
                    f"第 {retries + 1}/{self.MAX_RETRIES} 次重试，等待 {delay:.1f}s"
                )
                time.sleep(delay)
                request.meta["retry_times"] = retries + 1
                new_request = request.copy()
                new_request.dont_filter = True
                return new_request
            else:
                logger.error(
                    f"请求失败已达最大重试次数 [{request.url}] — HTTP {response.status}"
                )
        return response

    def process_exception(self, request, exception, spider):
        retries = request.meta.get("retry_times", 0)
        if retries < self.MAX_RETRIES:
            delay = self.BASE_DELAY * (2 ** retries) + random.uniform(0, 2)
            logger.warning(
                f"请求异常重试 [{request.url}] — {exception}，"
                f"第 {retries + 1}/{self.MAX_RETRIES} 次，等待 {delay:.1f}s"
            )
            time.sleep(delay)
            request.meta["retry_times"] = retries + 1
            new_request = request.copy()
            new_request.dont_filter = True
            return new_request
        return None


class SeleniumMiddleware:
    """
    Selenium 动态渲染中间件
    仅处理 request.meta['selenium'] == True 的请求
    从 Selenium 驱动池获取渲染后的页面源码，包装成 HtmlResponse 返回
    """

    def __init__(self, selenium_pool):
        self.selenium_pool = selenium_pool

    @classmethod
    def from_crawler(cls, crawler):
        pool = getattr(crawler.spider, "selenium_pool", None) if crawler.spider else None
        return cls(pool)

    def process_request(self, request, spider):
        if not request.meta.get("selenium"):
            return None

        if self.selenium_pool is None:
            logger.warning("Selenium 驱动池未初始化，跳过动态渲染")
            return None

        driver = self.selenium_pool.get_driver()
        try:
            driver.get(request.url)
            # 等待页面完全加载
            driver.implicitly_wait(10)
            body = driver.page_source
            current_url = driver.current_url

            return HtmlResponse(
                url=current_url,
                status=200,
                body=body,
                request=request,
                encoding="utf-8",
            )
        except Exception as e:
            logger.error(f"Selenium 渲染失败 [{request.url}]: {e}")
            return None
        finally:
            self.selenium_pool.return_driver(driver)
