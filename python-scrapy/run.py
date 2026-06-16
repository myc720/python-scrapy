#!/usr/bin/env python
"""
爬虫启动脚本
支持命令行参数选择爬虫、指定配置、覆盖设置

用法:
    python run.py --spider news
    python run.py --spider news --target news_example
    python run.py --spider news --config config/my_sites.yaml --target my_site
    python run.py --spider news --db-host 192.168.1.100 --db-user admin --db-password 123456
"""
import argparse
import os
import sys

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings


def parse_args():
    parser = argparse.ArgumentParser(
        description="网页数据采集系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py --spider news
  python run.py --spider news --target news_example
  python run.py --spider news --db-host 192.168.1.100 --db-password pass123
        """,
    )
    parser.add_argument(
        "--spider", "-s",
        default="news",
        help="爬虫名称 (默认: news)"
    )
    parser.add_argument(
        "--target", "-t",
        default=None,
        help="YAML 配置中的目标站点 key"
    )
    parser.add_argument(
        "--config", "-c",
        default=None,
        help="YAML 配置文件路径 (默认: config/spiders_config.yaml)"
    )
    parser.add_argument(
        "--db-host",
        default=None,
        help="MySQL 主机地址"
    )
    parser.add_argument(
        "--db-port",
        default=None,
        type=int,
        help="MySQL 端口"
    )
    parser.add_argument(
        "--db-user",
        default=None,
        help="MySQL 用户名"
    )
    parser.add_argument(
        "--db-password",
        default=None,
        help="MySQL 密码"
    )
    parser.add_argument(
        "--db-database",
        default=None,
        help="MySQL 数据库名"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # 加载 Scrapy 设置
    settings = get_project_settings()

    # 命令行覆盖数据库配置
    if args.db_host:
        settings["MYSQL_HOST"] = args.db_host
    if args.db_port:
        settings["MYSQL_PORT"] = args.db_port
    if args.db_user:
        settings["MYSQL_USER"] = args.db_user
    if args.db_password:
        settings["MYSQL_PASSWORD"] = args.db_password
    if args.db_database:
        settings["MYSQL_DATABASE"] = args.db_database

    # 创建 CrawlerProcess
    process = CrawlerProcess(settings)

    # 加载爬虫
    if args.spider == "news":
        from web_scraper.spiders.news_spider import NewsSpider
        config_path = args.config or "config/spiders_config.yaml"
        process.crawl(
            NewsSpider,
            config_path=config_path,
            target=args.target,
        )
    else:
        print(f"未知爬虫: {args.spider}")
        print("可用爬虫: news")
        sys.exit(1)

    # 启动
    process.start()


if __name__ == "__main__":
    main()
