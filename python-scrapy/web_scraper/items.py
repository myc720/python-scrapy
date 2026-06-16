"""
数据模型定义 — 新闻资讯Item
"""
import scrapy


class NewsItem(scrapy.Item):
    """新闻/资讯通用数据模型"""
    # 基本信息
    title = scrapy.Field()           # 标题
    content = scrapy.Field()         # 正文内容（纯文本或HTML）
    summary = scrapy.Field()         # 摘要/导语

    # 来源信息
    url = scrapy.Field()             # 原始URL（用于去重）
    source = scrapy.Field()          # 来源站点名称
    author = scrapy.Field()          # 作者
    category = scrapy.Field()        # 分类/栏目

    # 时间信息
    publish_time = scrapy.Field()    # 发布时间
    crawl_time = scrapy.Field()      # 采集时间

    # 媒体
    images = scrapy.Field()          # 图片URL列表

    # 标签
    tags = scrapy.Field()            # 标签/关键词列表

    # 原始数据（调试用）
    raw_html = scrapy.Field()        # 原始HTML（可选）
