"""定时任务调度模块

职责：
1. 按 cron 配置定时执行选题流水线
2. 也支持手动单次执行
3. 整合所有模块的完整流程
"""

import time
from datetime import datetime, timedelta, timezone

import schedule
from loguru import logger

from .config_loader import get_settings
from .notifier import Notifier
from .rss_fetcher import RSSFetcher
from .scorer import TopicScorer
from .storage import TopicStorage


class TopicPipeline:
    """选题流水线 - 整合所有模块"""

    def __init__(self):
        self.fetcher = RSSFetcher()
        self.scorer = TopicScorer()
        self.storage = TopicStorage()
        self.notifier = Notifier()

    def run(self):
        """执行完整的选题流水线"""
        now = datetime.now(timezone(timedelta(hours=8)))
        logger.info(f"{'='*50}")
        logger.info(f"开始执行选题流水线 - {now.strftime('%Y-%m-%d %H:%M')}")
        logger.info(f"{'='*50}")

        try:
            # Step 1: 抓取 RSS
            logger.info("[Step 1/4] 抓取信息源...")
            items = self.fetcher.fetch_all()
            if not items:
                logger.warning("未抓取到任何内容，流程终止")
                return

            # Step 2: AI 打分
            logger.info(f"[Step 2/4] AI 打分（{len(items)} 条待评）...")
            top_topics = self.scorer.score_topics(items)
            if not top_topics:
                logger.warning("打分后无有效选题，流程终止")
                return

            # Step 3: 存储
            logger.info(f"[Step 3/4] 保存选题（{len(top_topics)} 条）...")
            filepath = self.storage.save(top_topics, run_date=now)

            # Step 4: 推送通知
            logger.info("[Step 4/4] 推送通知...")
            self.notifier.notify(top_topics)

            # 清理旧文件
            self.storage.cleanup_old_files()

            logger.info(f"✅ 流水线执行完毕，选题已保存至: {filepath}")

        except Exception as e:
            logger.error(f"❌ 流水线执行异常: {e}")
            raise

    def close(self):
        """释放资源"""
        self.fetcher.close()
        self.notifier.close()


class TopicScheduler:
    """定时调度器"""

    def __init__(self):
        settings = get_settings()
        schedule_config = settings.get("schedule", {})

        self.cron_expr = schedule_config.get("cron", "30 7 * * *")
        self.tz_name = schedule_config.get("timezone", "Asia/Shanghai")

        # 解析简单的 cron（只支持固定时间）
        self.hour, self.minute = self._parse_simple_cron(self.cron_expr)

    def _parse_simple_cron(self, cron_expr: str) -> tuple[int, int]:
        """解析简单 cron 表达式，提取小时和分钟"""
        parts = cron_expr.strip().split()
        if len(parts) >= 2:
            try:
                minute = int(parts[0])
                hour = int(parts[1])
                return hour, minute
            except ValueError:
                pass
        # 默认早上 7:30
        return 7, 30

    def start(self):
        """启动定时调度（阻塞式）"""
        time_str = f"{self.hour:02d}:{self.minute:02d}"
        logger.info(f"定时调度已启动，每日 {time_str} 执行选题流水线")
        logger.info("按 Ctrl+C 退出")

        # 注册定时任务
        schedule.every().day.at(time_str).do(self._run_pipeline)

        # 阻塞式运行
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # 每分钟检查一次
        except KeyboardInterrupt:
            logger.info("调度器已停止")

    def _run_pipeline(self):
        """执行一次流水线"""
        pipeline = TopicPipeline()
        try:
            pipeline.run()
        except Exception as e:
            logger.error(f"定时任务执行失败: {e}")
        finally:
            pipeline.close()
