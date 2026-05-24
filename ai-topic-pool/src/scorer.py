"""Agent 选题筛选与打分模块

职责：
1. 将 RSS 抓取到的 FeedItem 列表提交给 LLM
2. LLM 按 scoring.yaml 中定义的维度打分
3. 计算加权总分
4. 输出 Top N 的 ScoredTopic 列表
"""

import json
from typing import Optional

import anthropic
from loguru import logger

from .config_loader import get_env, get_scoring, get_settings
from .models import FeedItem, ScoredTopic


class TopicScorer:
    """AI 选题打分器"""

    def __init__(self):
        self.settings = get_settings()
        self.scoring_config = get_scoring()

        # LLM 配置
        llm_config = self.settings.get("llm", {})
        self.provider = llm_config.get("provider", "anthropic")
        self.model = llm_config.get("model", "claude-sonnet-4-20250514")
        self.max_tokens = llm_config.get("max_tokens", 2000)
        self.temperature = llm_config.get("temperature", 0.3)

        # 打分配置
        self.dimensions = self.scoring_config.get("scoring_dimensions", [])
        self.weights = {d["name"]: d["weight"] for d in self.dimensions}
        self.top_n = self.scoring_config.get("top_n", 5)
        self.min_score = self.scoring_config.get("min_score_threshold", 5.0)
        self.persona = self.scoring_config.get("persona_context", "")

        # 初始化 API 客户端
        self.client = self._init_client()

    def _init_client(self) -> anthropic.Anthropic:
        """初始化 Anthropic 客户端"""
        api_key = get_env("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY 未设置。请在 .env 文件中配置。"
            )
        return anthropic.Anthropic(api_key=api_key)

    def score_topics(self, items: list[FeedItem]) -> list[ScoredTopic]:
        """对信息条目列表进行打分，返回 Top N 选题"""
        if not items:
            logger.warning("没有待打分的条目")
            return []

        logger.info(f"开始对 {len(items)} 条内容进行 AI 打分...")

        # 分批处理（每批最多 15 条，避免单次 prompt 过长）
        batch_size = 15
        all_scored: list[ScoredTopic] = []

        for i in range(0, len(items), batch_size):
            batch = items[i : i + batch_size]
            batch_num = i // batch_size + 1
            total_batches = (len(items) + batch_size - 1) // batch_size
            logger.info(f"  处理第 {batch_num}/{total_batches} 批（{len(batch)} 条）...")

            scored = self._score_batch(batch)
            if scored:
                all_scored.extend(scored)

        # 按总分排序
        all_scored.sort(key=lambda x: x.total_score, reverse=True)

        # 过滤低分 + 取 Top N
        all_scored = [t for t in all_scored if t.total_score >= self.min_score]
        top_topics = all_scored[: self.top_n]

        logger.info(
            f"打分完成：{len(all_scored)} 条通过阈值，输出 Top {len(top_topics)}"
        )

        return top_topics

    def _score_batch(self, items: list[FeedItem]) -> list[ScoredTopic]:
        """对一批条目进行打分"""
        prompt = self._build_scoring_prompt(items)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                messages=[{"role": "user", "content": prompt}],
            )

            # 提取响应文本
            response_text = response.content[0].text
            return self._parse_scoring_response(response_text, items)

        except anthropic.APIError as e:
            logger.error(f"API 调用失败: {e}")
            return []
        except Exception as e:
            logger.error(f"打分过程异常: {e}")
            return []

    def _build_scoring_prompt(self, items: list[FeedItem]) -> str:
        """构建打分 prompt"""
        # 构建条目列表
        items_text = ""
        for idx, item in enumerate(items, 1):
            items_text += f"""
---
[{idx}] 标题: {item.title}
来源: {item.source_name} ({item.category})
摘要: {item.summary[:300] if item.summary else '无摘要'}
链接: {item.link}
---"""

        # 构建打分维度说明
        dimensions_text = ""
        for d in self.dimensions:
            dimensions_text += f"  - {d['name']}（权重 {d['weight']}）: {d['description']}\n"

        prompt = f"""你是一个专业的 AI 内容选题顾问。请基于以下人设和评分标准，对候选内容进行打分和选题建议。

## 人设背景
{self.persona}

## 评分维度（每项 1-10 分）
{dimensions_text}

## 候选内容列表
{items_text}

## 输出要求

请以 JSON 数组格式输出，每条内容一个对象。**只输出 JSON，不要其他文字。**

格式：
```json
[
  {{
    "index": 1,
    "novelty": 7,
    "china_relevance": 8,
    "depth_potential": 6,
    "viral_potential": 7,
    "topic_angle": "可以从XX角度切入，重点讲XX",
    "suggested_title": "一个适合小红书的中文标题建议"
  }}
]
```

注意：
1. 每条内容都要打分，不要遗漏
2. 打分要有区分度，不要都打高分或低分
3. topic_angle 要具体、可操作，不要泛泛而谈
4. suggested_title 要符合小红书风格（吸引点击但不标题党）
5. 只输出 JSON 数组，不要包含 markdown 代码块标记"""

        return prompt

    def _parse_scoring_response(
        self, response_text: str, items: list[FeedItem]
    ) -> list[ScoredTopic]:
        """解析 LLM 返回的打分结果"""
        # 清理响应（去掉可能的 markdown 代码块标记）
        text = response_text.strip()
        if text.startswith("```"):
            # 移除 ```json 和结尾 ```
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if len(lines) > 2 else text

        try:
            scores_list = json.loads(text)
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {e}")
            logger.debug(f"原始响应: {response_text[:500]}")
            # 尝试从响应中提取 JSON
            scores_list = self._extract_json_from_text(response_text)
            if not scores_list:
                return []

        scored_topics: list[ScoredTopic] = []

        for score_data in scores_list:
            idx = score_data.get("index", 0) - 1  # 转为 0-based index
            if idx < 0 or idx >= len(items):
                continue

            item = items[idx]

            # 提取各维度分数
            novelty = float(score_data.get("novelty", 5))
            china_relevance = float(score_data.get("china_relevance", 5))
            depth_potential = float(score_data.get("depth_potential", 5))
            viral_potential = float(score_data.get("viral_potential", 5))

            # 计算加权总分
            total = (
                novelty * self.weights.get("novelty", 0.25)
                + china_relevance * self.weights.get("china_relevance", 0.30)
                + depth_potential * self.weights.get("depth_potential", 0.20)
                + viral_potential * self.weights.get("viral_potential", 0.25)
            )

            scored_topics.append(
                ScoredTopic(
                    title=item.title,
                    link=item.link,
                    source_name=item.source_name,
                    category=item.category,
                    summary=item.summary,
                    novelty=novelty,
                    china_relevance=china_relevance,
                    depth_potential=depth_potential,
                    viral_potential=viral_potential,
                    total_score=round(total, 2),
                    topic_angle=score_data.get("topic_angle", ""),
                    suggested_title=score_data.get("suggested_title", ""),
                )
            )

        return scored_topics

    def _extract_json_from_text(self, text: str) -> Optional[list]:
        """尝试从文本中提取 JSON 数组"""
        import re

        # 尝试匹配 [...] 结构
        match = re.search(r"\[[\s\S]*\]", text)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return None
