"""RSS 信息源抓取模块

职责：
1. 从 sources.yaml 读取 RSS 源列表
2. 并发抓取所有启用的 RSS 源
3. 按关键词筛选 AI 相关内容
4. 过滤过期内容
5. 去重后输出 FeedItem 列表
"""

import re
from datetime import datetime, timezone
from html import unescape
from typing import Optional

import feedparser
import httpx
from dateutil import parser as date_parser
from loguru import logger

from .config_loader import get_sources
from .models import FeedItem


class RSSFetcher:
    """RSS 信息源抓取器"""

    def __init__(self):
        sources_config = get_sources()
        self.rss_sources = sources_config.get("rss_sources", [])
        self.filter_config = sources_config.get("filter", {})

        self.ai_keywords = [
            kw.lower() for kw in self.filter_config.get("ai_keywords", [])
        ]
        self.exclude_keywords = [
            kw.lower() for kw in self.filter_config.get("exclude_keywords", [])
        ]
        self.max_items_per_source = self.filter_config.get("max_items_per_source", 20)
        self.max_age_days = self.filter_config.get("max_age_days", 3)

        # HTTP 客户端配置
        self.http_client = httpx.Client(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "AI-Topic-Pool/1.0 (RSS Reader; +https://github.com/GUITANCN/MySpace)"
            },
        )

    def fetch_all(self) -> list[FeedItem]:
        """抓取所有启用的 RSS 源，返回筛选后的条目列表"""
        all_items: list[FeedItem] = []

        enabled_sources = [s for s in self.rss_sources if s.get("enabled", True)]
        logger.info(f"开始抓取 {len(enabled_sources)} 个信息源...")

        for source in enabled_sources:
            try:
                items = self._fetch_source(source)
                all_items.extend(items)
                logger.info(
                    f"  ✓ {source['name']}: 获取 {len(items)} 条有效内容"
                )
            except Exception as e:
                logger.warning(f"  ✗ {source['name']}: 抓取失败 - {e}")

        # 全局去重（按链接）
        all_items = self._deduplicate(all_items)
        logger.info(f"去重后共 {len(all_items)} 条内容")

        # 按发布时间排序（最新的在前）
        all_items.sort(
            key=lambda x: x.published_at or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )

        return all_items

    def _fetch_source(self, source: dict) -> list[FeedItem]:
        """抓取单个 RSS 源"""
        name = source["name"]
        url = source["url"]
        category = source.get("category", "general")
        language = source.get("language", "en")

        # 抓取 RSS 内容
        try:
            response = self.http_client.get(url)
            response.raise_for_status()
            content = response.text
        except httpx.HTTPError as e:
            raise RuntimeError(f"HTTP 请求失败: {e}")

        # 解析 RSS
        feed = feedparser.parse(content)
        if feed.bozo and not feed.entries:
            raise RuntimeError(f"RSS 解析失败: {feed.bozo_exception}")

        items: list[FeedItem] = []
        for entry in feed.entries[: self.max_items_per_source]:
            item = self._parse_entry(entry, name, category, language)
            if item and self._passes_filter(item, category):
                items.append(item)

        return items

    def _parse_entry(
        self, entry: dict, source_name: str, category: str, language: str
    ) -> Optional[FeedItem]:
        """解析单条 RSS 条目"""
        title = self._clean_html(entry.get("title", "")).strip()
        if not title:
            return None

        link = entry.get("link", "")
        summary = self._clean_html(
            entry.get("summary", entry.get("description", ""))
        ).strip()

        # 解析发布时间
        published_at = self._parse_date(entry)

        # 过滤过期内容
        if published_at and self._is_too_old(published_at):
            return None

        # 提取标签
        tags = [
            tag.get("term", "")
            for tag in entry.get("tags", [])
            if tag.get("term")
        ]

        return FeedItem(
            title=title,
            link=link,
            source_name=source_name,
            category=category,
            language=language,
            published_at=published_at,
            summary=summary[:1000],  # 截断摘要
            tags=tags,
        )

    def _passes_filter(self, item: FeedItem, category: str) -> bool:
        """检查条目是否通过筛选条件"""
        text = f"{item.title} {item.summary} {' '.join(item.tags)}".lower()

        # 排除关键词检查
        for kw in self.exclude_keywords:
            if kw in text:
                return False

        # AI 专属源不需要关键词过滤
        if category in ("ai_specific", "official_blog"):
            return True

        # 通用源需要匹配 AI 关键词
        for kw in self.ai_keywords:
            if kw in text:
                return True

        return False

    def _parse_date(self, entry: dict) -> Optional[datetime]:
        """解析条目的发布时间"""
        date_fields = ["published", "updated", "created"]
        for field in date_fields:
            raw_date = entry.get(f"{field}_parsed") or entry.get(field)
            if raw_date:
                try:
                    if isinstance(raw_date, str):
                        dt = date_parser.parse(raw_date)
                    else:
                        # feedparser 的 time.struct_time
                        from time import mktime
                        dt = datetime.fromtimestamp(mktime(raw_date), tz=timezone.utc)

                    # 确保有时区信息
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    return dt
                except (ValueError, TypeError, OverflowError):
                    continue
        return None

    def _is_too_old(self, published_at: datetime) -> bool:
        """检查内容是否过期"""
        now = datetime.now(timezone.utc)
        age = now - published_at
        return age.days > self.max_age_days

    def _deduplicate(self, items: list[FeedItem]) -> list[FeedItem]:
        """按链接去重"""
        seen_links: set[str] = set()
        unique_items: list[FeedItem] = []

        for item in items:
            # 用链接去重，无链接的用标题
            key = item.link or item.title
            if key not in seen_links:
                seen_links.add(key)
                unique_items.append(item)

        return unique_items

    @staticmethod
    def _clean_html(text: str) -> str:
        """清除 HTML 标签"""
        if not text:
            return ""
        # 移除 HTML 标签
        clean = re.sub(r"<[^>]+>", "", text)
        # 解码 HTML 实体
        clean = unescape(clean)
        # 压缩多余空白
        clean = re.sub(r"\s+", " ", clean)
        return clean.strip()

    def close(self):
        """关闭 HTTP 客户端"""
        self.http_client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
