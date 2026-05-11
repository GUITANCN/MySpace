"""推送通知模块

职责：
1. 将每日选题 Top N 推送到飞书/企业微信
2. 支持控制台输出（开发调试）
3. 格式化为可读的通知消息
"""

import json
from datetime import datetime, timedelta, timezone

import httpx
from loguru import logger

from .config_loader import get_env, get_settings
from .models import ScoredTopic


class Notifier:
    """通知推送器"""

    def __init__(self):
        settings = get_settings()
        self.notification_config = settings.get("notification", {})
        self.http_client = httpx.Client(timeout=10.0)

    def notify(self, topics: list[ScoredTopic]):
        """推送选题通知到所有启用的渠道"""
        if not topics:
            logger.warning("没有选题可推送")
            return

        # 控制台输出
        if self.notification_config.get("console", {}).get("enabled", True):
            self._notify_console(topics)

        # 飞书
        if self.notification_config.get("feishu", {}).get("enabled", False):
            self._notify_feishu(topics)

        # 企业微信
        if self.notification_config.get("wecom", {}).get("enabled", False):
            self._notify_wecom(topics)

    def _notify_console(self, topics: list[ScoredTopic]):
        """控制台输出（开发调试用）"""
        now = datetime.now(timezone(timedelta(hours=8)))
        print("\n" + "=" * 60)
        print(f"  📋 每日 AI 选题 Top {len(topics)} - {now.strftime('%Y-%m-%d')}")
        print("=" * 60)

        for rank, topic in enumerate(topics, 1):
            print(f"\n  #{rank} [{topic.total_score:.1f}分] {topic.suggested_title or topic.title}")
            print(f"      来源: {topic.source_name}")
            print(f"      角度: {topic.topic_angle[:80]}" if topic.topic_angle else "")
            print(f"      链接: {topic.link}")

        print("\n" + "=" * 60 + "\n")

    def _notify_feishu(self, topics: list[ScoredTopic]):
        """飞书 webhook 推送"""
        webhook_url = get_env("FEISHU_WEBHOOK_URL")
        if not webhook_url:
            logger.warning("飞书 webhook URL 未配置，跳过推送")
            return

        # 构建飞书富文本消息
        now = datetime.now(timezone(timedelta(hours=8)))
        content = self._build_feishu_content(topics, now)

        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"📋 每日 AI 选题 Top {len(topics)} - {now.strftime('%m/%d')}",
                    },
                    "template": "blue",
                },
                "elements": content,
            },
        }

        try:
            resp = self.http_client.post(webhook_url, json=payload)
            resp.raise_for_status()
            logger.info("飞书推送成功")
        except httpx.HTTPError as e:
            logger.error(f"飞书推送失败: {e}")

    def _build_feishu_content(self, topics: list[ScoredTopic], now: datetime) -> list:
        """构建飞书卡片内容"""
        elements = []

        for rank, topic in enumerate(topics, 1):
            title_text = topic.suggested_title or topic.title
            score_text = f"⭐ {topic.total_score:.1f}/10"

            # 主标题行
            elements.append(
                {
                    "tag": "markdown",
                    "content": f"**#{rank} {title_text}**  {score_text}",
                }
            )

            # 详情
            detail_parts = []
            if topic.topic_angle:
                detail_parts.append(f"💡 {topic.topic_angle[:100]}")
            detail_parts.append(f"📎 [{topic.source_name}]({topic.link})")

            elements.append(
                {
                    "tag": "markdown",
                    "content": "\n".join(detail_parts),
                }
            )

            # 分隔线
            if rank < len(topics):
                elements.append({"tag": "hr"})

        # 底部提示
        elements.append(
            {
                "tag": "note",
                "elements": [
                    {
                        "tag": "plain_text",
                        "content": f"生成时间: {now.strftime('%H:%M')} | 完整报告见 output 目录",
                    }
                ],
            }
        )

        return elements

    def _notify_wecom(self, topics: list[ScoredTopic]):
        """企业微信 webhook 推送"""
        webhook_url = get_env("WECOM_WEBHOOK_URL")
        if not webhook_url:
            logger.warning("企业微信 webhook URL 未配置，跳过推送")
            return

        # 构建 Markdown 消息
        now = datetime.now(timezone(timedelta(hours=8)))
        lines = [
            f"## 📋 每日 AI 选题 Top {len(topics)}",
            f"> {now.strftime('%Y-%m-%d %H:%M')}",
            "",
        ]

        for rank, topic in enumerate(topics, 1):
            title_text = topic.suggested_title or topic.title
            lines.append(
                f"**#{rank}** [{title_text}]({topic.link}) `{topic.total_score:.1f}分`"
            )
            if topic.topic_angle:
                lines.append(f"> 💡 {topic.topic_angle[:80]}")
            lines.append("")

        payload = {
            "msgtype": "markdown",
            "markdown": {"content": "\n".join(lines)},
        }

        try:
            resp = self.http_client.post(webhook_url, json=payload)
            resp.raise_for_status()
            logger.info("企业微信推送成功")
        except httpx.HTTPError as e:
            logger.error(f"企业微信推送失败: {e}")

    def close(self):
        """关闭 HTTP 客户端"""
        self.http_client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
