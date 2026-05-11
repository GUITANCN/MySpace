#!/usr/bin/env python3
"""AI 选题池 - 入口文件

用法：
    # 单次执行（手动运行）
    python main.py run

    # 启动定时调度（每日自动执行）
    python main.py schedule

    # 查看最近选题
    python main.py latest
"""

import sys
from pathlib import Path

# 确保项目根目录在 Python 路径中
sys.path.insert(0, str(Path(__file__).parent))

from src.scheduler import TopicPipeline, TopicScheduler
from src.storage import TopicStorage


def cmd_run():
    """手动执行一次选题流水线"""
    pipeline = TopicPipeline()
    try:
        pipeline.run()
    finally:
        pipeline.close()


def cmd_schedule():
    """启动定时调度"""
    scheduler = TopicScheduler()
    scheduler.start()


def cmd_latest():
    """查看最新选题"""
    storage = TopicStorage()
    latest = storage.get_latest()
    if latest:
        print(f"\n最新选题文件: {latest}")
        print("-" * 40)
        print(latest.read_text(encoding="utf-8"))
    else:
        print("暂无选题文件，请先运行: python main.py run")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    command = sys.argv[1].lower()

    commands = {
        "run": cmd_run,
        "schedule": cmd_schedule,
        "latest": cmd_latest,
    }

    if command in commands:
        commands[command]()
    else:
        print(f"未知命令: {command}")
        print(f"可用命令: {', '.join(commands.keys())}")
        sys.exit(1)


if __name__ == "__main__":
    main()
