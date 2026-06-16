#!/usr/bin/env python
"""
定时任务调度器
基于 schedule 库，按配置的间隔运行爬虫

用法:
    python scheduler.py                           # 使用默认配置
    python scheduler.py --config config/my.yaml   # 指定配置
    python scheduler.py --once                    # 仅运行一次（测试用）
"""
import argparse
import logging
import os
import signal
import sys
import time
from datetime import datetime, timedelta

import schedule
import yaml
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

logger = logging.getLogger("scheduler")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# 运行记录
_last_run_time: dict[str, datetime] = {}


def load_config(config_path: str) -> dict:
    """加载YAML配置"""
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        logger.error(f"配置文件不存在: {config_path}")
        return {}
    except yaml.YAMLError as e:
        logger.error(f"YAML 解析失败: {e}")
        return {}


def run_spider(spider_name: str, target: str = None, config_path: str = None):
    """
    执行单个爬虫任务
    """
    from web_scraper.spiders.news_spider import NewsSpider

    settings = get_project_settings()
    process = CrawlerProcess(settings)

    if spider_name == "news":
        process.crawl(
            NewsSpider,
            config_path=config_path or "config/spiders_config.yaml",
            target=target,
        )
    else:
        logger.error(f"未知爬虫: {spider_name}")
        return

    start = datetime.now()
    logger.info(f">>> 开始执行: spider={spider_name}, target={target or 'default'}")
    process.start()
    elapsed = datetime.now() - start
    logger.info(f"<<< 执行完成: 耗时 {elapsed.total_seconds():.1f}s")
    _last_run_time[f"{spider_name}:{target or 'default'}"] = datetime.now()


def run_all_sites(config: dict):
    """
    按配置文件依次运行所有站点
    """
    sites = config.get("sites", {})
    if not sites:
        logger.warning("配置中没有站点，跳过")
        return

    parallel = config.get("scheduler", {}).get("parallel", False)

    if parallel:
        # 并行模式（使用多线程）
        import threading
        threads = []
        for key, site_config in sites.items():
            t = threading.Thread(
                target=run_spider,
                args=(site_config.get("name", "news"), key),
            )
            threads.append(t)
            t.start()
            time.sleep(1)  # 错开启动时间

        for t in threads:
            t.join()
    else:
        # 串行模式
        for key, site_config in sites.items():
            run_spider(site_config.get("name", "news"), key)
            time.sleep(5)  # 间隔执行


def main():
    parser = argparse.ArgumentParser(description="爬虫定时调度器")
    parser.add_argument(
        "--config", "-c",
        default="config/spiders_config.yaml",
        help="配置文件路径"
    )
    parser.add_argument(
        "--once", action="store_true",
        help="仅运行一次后退出（测试用）"
    )
    parser.add_argument(
        "--interval", "-i",
        type=int,
        default=None,
        help="调度间隔（分钟），覆盖配置文件设置"
    )
    args = parser.parse_args()

    config = load_config(args.config)

    # 确定调度间隔
    interval = args.interval
    if interval is None:
        interval = config.get("scheduler", {}).get("interval_minutes", 60)
    if interval <= 0:
        interval = 60
        logger.info("未配置有效间隔，默认使用 60 分钟")

    if args.once:
        logger.info("单次运行模式")
        run_all_sites(config)
        logger.info("运行完毕，退出")
        return

    logger.info(f"定时调度已启动，间隔: {interval} 分钟")
    logger.info(f"按 Ctrl+C 停止调度")

    # 立即运行一次
    run_all_sites(config)

    # 注册定时任务
    schedule.every(interval).minutes.do(run_all_sites, config)

    # 优雅关闭
    def shutdown(signum, frame):
        logger.info("收到停止信号，正在退出...")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # 主循环
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    main()
