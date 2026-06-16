"""
新闻资讯示例爬虫
演示如何使用 BaseNewsSpider 配合 YAML 配置
实际使用时请根据目标网站修改 extraction_rules
"""
import yaml

from web_scraper.spiders.base_spider import BaseNewsSpider


class NewsSpider(BaseNewsSpider):
    """
    通用新闻爬虫 — 从 YAML 配置读取参数

    使用方式:
        scrapy crawl news
    或:
        python run.py --spider news --config config/spiders_config.yaml
    """
    name = "news"

    def __init__(self, config_path: str = None, target: str = None, *args, **kwargs):
        # 先加载配置
        config = self._load_config(config_path, target)
        super().__init__(config=config, *args, **kwargs)

    def _load_config(self, config_path: str = None, target: str = None) -> dict:
        """
        从 YAML 配置文件中加载指定站点的配置

        YAML 结构:
        sites:
          news_site_1:
            name: "site1"
            start_urls: [...]
            extraction_rules: {...}
            ...
        """
        path = config_path or "config/spiders_config.yaml"
        try:
            with open(path, "r", encoding="utf-8") as f:
                all_config = yaml.safe_load(f)
        except FileNotFoundError:
            return {}
        except yaml.YAMLError as e:
            import logging
            logging.getLogger(__name__).error(f"YAML 解析失败: {e}")
            return {}

        sites = all_config.get("sites", {})
        if target and target in sites:
            return sites[target]

        # 默认取第一个
        if sites:
            first = list(sites.values())[0]
            return first

        return {}
