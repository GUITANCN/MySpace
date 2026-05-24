"""数据模型定义"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class FeedItem:
    """单条信息源条目"""

    title: str
    link: str
    source_name: str
    category: str
    language: str
    published_at: Optional[datetime] = None
    summary: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "link": self.link,
            "source_name": self.source_name,
            "category": self.category,
            "language": self.language,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "summary": self.summary[:500],  # 截断过长摘要
            "tags": self.tags,
        }


@dataclass
class ScoredTopic:
    """评分后的选题"""

    title: str
    link: str
    source_name: str
    category: str
    summary: str = ""

    # 打分维度
    novelty: float = 0.0
    china_relevance: float = 0.0
    depth_potential: float = 0.0
    viral_potential: float = 0.0

    # 加权总分
    total_score: float = 0.0

    # Agent 给出的选题角度建议
    topic_angle: str = ""

    # Agent 给出的标题建议
    suggested_title: str = ""

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "link": self.link,
            "source_name": self.source_name,
            "category": self.category,
            "summary": self.summary[:300],
            "scores": {
                "novelty": self.novelty,
                "china_relevance": self.china_relevance,
                "depth_potential": self.depth_potential,
                "viral_potential": self.viral_potential,
                "total": self.total_score,
            },
            "topic_angle": self.topic_angle,
            "suggested_title": self.suggested_title,
        }
