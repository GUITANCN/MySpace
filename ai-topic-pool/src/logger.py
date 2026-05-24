"""日志配置"""

import sys
from pathlib import Path

from loguru import logger

from .config_loader import ROOT_DIR, get_settings


def setup_logger():
    """初始化日志配置"""
    settings = get_settings()
    log_config = settings.get("logging", {})

    level = log_config.get("level", "INFO")
    log_file = ROOT_DIR / log_config.get("file", "logs/topic_pool.log")
    max_size_mb = log_config.get("max_size_mb", 10)
    backup_count = log_config.get("backup_count", 5)

    # 确保日志目录存在
    log_file.parent.mkdir(parents=True, exist_ok=True)

    # 移除默认 handler
    logger.remove()

    # 控制台输出
    logger.add(
        sys.stderr,
        level=level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    )

    # 文件输出
    logger.add(
        str(log_file),
        level=level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
        rotation=f"{max_size_mb} MB",
        retention=backup_count,
        encoding="utf-8",
    )

    return logger


# 初始化
setup_logger()
