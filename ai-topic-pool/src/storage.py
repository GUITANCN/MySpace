"""选题池存储与输出模块

职责：
1. 将打分后的 Top N 选题存储为 Markdown 或 JSON 文件
2. 按日期组织文件结构
3. 自动清理过期文件
4. 生成可读性强的每日选题报告
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from loguru import logger

from .config_loader import ROOT_DIR, get_settings
from .models import ScoredTopic


class TopicStorage:
    """选题池存储管理器"""

    def __init__(self):
        settings = get_settings()
        storage_config = settings.get("storage", {})

        self.output_dir = ROOT_DIR / storage_config.get("output_dir", "output")
        self.format = storage_config.get("format", "markdown")
        self.retention_days = storage_config.get("retention_days", 30)

        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save(self, topics: list[ScoredTopic], run_date: datetime = None) -> Path:
        """保存选题列表到文件，返回文件路径"""
        if run_date is None:
            run_date = datetime.now(timezone(timedelta(hours=8)))  # 东八区

        date_str = run_date.strftime("%Y-%m-%d")

        if self.format == "markdown":
            filepath = self._save_markdown(topics, date_str)
        else:
            filepath = self._save_json(topics, date_str)

        logger.info(f"选题已保存: {filepath}")
        return filepath

    def _save_markdown(self, topics: list[ScoredTopic], date_str: str) -> Path:
        """保存为 Markdown 格式"""
        filepath = self.output_dir / f"{date_str}_topics.md"

        lines = [
            f"# 每日 AI 选题 - {date_str}",
            "",
            f"> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"> 共 {len(topics)} 条推荐选题",
            "",
            "---",
            "",
        ]

        for rank, topic in enumerate(topics, 1):
            lines.extend(
                [
                    f"## #{rank} {topic.suggested_title or topic.title}",
                    "",
                    f"**综合评分: {topic.total_score:.1f}/10**",
                    "",
                    "| 维度 | 分数 |",
                    "|------|------|",
                    f"| 新颖度 | {topic.novelty:.0f}/10 |",
                    f"| 中国用户相关度 | {topic.china_relevance:.0f}/10 |",
                    f"| 深度写作潜力 | {topic.depth_potential:.0f}/10 |",
                    f"| 小红书爆款潜力 | {topic.viral_potential:.0f}/10 |",
                    "",
                    f"**原始标题**: {topic.title}",
                    f"**来源**: {topic.source_name} ({topic.category})",
                    f"**链接**: {topic.link}",
                    "",
                ]
            )

            if topic.summary:
                lines.extend(
                    [
                        f"**摘要**: {topic.summary[:200]}",
                        "",
                    ]
                )

            if topic.topic_angle:
                lines.extend(
                    [
                        f"**选题角度建议**: {topic.topic_angle}",
                        "",
                    ]
                )

            lines.extend(["---", ""])

        # 添加操作指南
        lines.extend(
            [
                "## 今日操作建议",
                "",
                "- [ ] 审阅以上选题，标记 1-2 个今天要写的",
                "- [ ] 对选中的选题，记录你的独特视角/真实体验",
                "- [ ] 将未选中但有价值的选题归档到「选题库」",
                "",
            ]
        )

        filepath.write_text("\n".join(lines), encoding="utf-8")
        return filepath

    def _save_json(self, topics: list[ScoredTopic], date_str: str) -> Path:
        """保存为 JSON 格式"""
        filepath = self.output_dir / f"{date_str}_topics.json"

        data = {
            "date": date_str,
            "generated_at": datetime.now().isoformat(),
            "count": len(topics),
            "topics": [topic.to_dict() for topic in topics],
        }

        filepath.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return filepath

    def cleanup_old_files(self):
        """清理超过保留天数的旧文件"""
        if self.retention_days <= 0:
            return

        cutoff_date = datetime.now() - timedelta(days=self.retention_days)
        removed_count = 0

        for filepath in self.output_dir.iterdir():
            if filepath.is_file() and filepath.stat().st_mtime < cutoff_date.timestamp():
                filepath.unlink()
                removed_count += 1

        if removed_count > 0:
            logger.info(f"已清理 {removed_count} 个过期文件")

    def get_latest(self) -> Path | None:
        """获取最新的选题文件"""
        ext = ".md" if self.format == "markdown" else ".json"
        files = sorted(
            self.output_dir.glob(f"*_topics{ext}"), reverse=True
        )
        return files[0] if files else None

    def list_recent(self, days: int = 7) -> list[Path]:
        """列出最近几天的选题文件"""
        ext = ".md" if self.format == "markdown" else ".json"
        files = sorted(
            self.output_dir.glob(f"*_topics{ext}"), reverse=True
        )
        return files[:days]
