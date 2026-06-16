"""
Selenium WebDriver 池化封装
- Headless Chrome 实例池
- 自动回收与资源管理
- 页面加载超时控制
"""
import logging
import queue
import threading
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException, WebDriverException

logger = logging.getLogger(__name__)


class SeleniumDriverPool:
    """
    Headless Chrome 驱动池
    线程安全，自动回收
    """

    def __init__(self, pool_size: int = 3,
                 headless: bool = True,
                 page_load_timeout: int = 30,
                 implicit_wait: int = 10):
        self.pool_size = pool_size
        self.headless = headless
        self.page_load_timeout = page_load_timeout
        self.implicit_wait = implicit_wait
        self._queue: queue.Queue = queue.Queue(maxsize=pool_size)
        self._lock = threading.Lock()
        self._created = 0

    def _create_driver(self) -> webdriver.Chrome:
        """创建新的 Chrome 驱动实例"""
        options = Options()
        if self.headless:
            options.add_argument("--headless=new")
        # 基础反检测参数
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--window-size=1920,1080")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        # 禁用自动化检测特征
        prefs = {
            "profile.default_content_setting_values.notifications": 2,
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False,
        }
        options.add_experimental_option("prefs", prefs)

        driver = webdriver.Chrome(options=options)
        driver.set_page_load_timeout(self.page_load_timeout)
        driver.implicitly_wait(self.implicit_wait)

        # 注入JS隐藏 webdriver 特征
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        logger.info("Chrome 驱动实例已创建")
        return driver

    def get_driver(self) -> webdriver.Chrome:
        """获取一个可用驱动（优先从池中取，池空则创建）"""
        try:
            return self._queue.get_nowait()
        except queue.Empty:
            with self._lock:
                if self._created < self.pool_size:
                    self._created += 1
                    return self._create_driver()
            # 池已满，阻塞等待归还
            logger.debug("等待驱动实例归还...")
            return self._queue.get(timeout=60)

    def return_driver(self, driver: webdriver.Chrome) -> None:
        """归还驱动到池中"""
        try:
            # 清理 cookies、缓存
            driver.delete_all_cookies()
        except WebDriverException:
            # 驱动已不可用，丢弃
            logger.warning("驱动实例已断开，丢弃")
            with self._lock:
                self._created -= 1
            return

        try:
            self._queue.put_nowait(driver)
        except queue.Full:
            # 池已满，销毁多余驱动
            driver.quit()
            with self._lock:
                self._created -= 1
            logger.debug("多余驱动已销毁")

    def destroy(self) -> None:
        """销毁所有驱动实例"""
        while True:
            try:
                driver = self._queue.get_nowait()
                driver.quit()
            except queue.Empty:
                break
        self._created = 0
        logger.info("所有 Chrome 驱动实例已销毁")

    def __del__(self):
        self.destroy()


def wait_for_element(driver, selector: str, by: str = By.CSS_SELECTOR,
                     timeout: int = 10):
    """等待元素出现并返回"""
    try:
        element = WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((by, selector))
        )
        return element
    except TimeoutException:
        return None
