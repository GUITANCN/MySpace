"""配置加载器 - 读取 YAML 配置文件"""

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent
CONFIG_DIR = ROOT_DIR / "config"


def load_yaml(filename: str) -> dict[str, Any]:
    """加载指定的 YAML 配置文件"""
    filepath = CONFIG_DIR / filename
    if not filepath.exists():
        raise FileNotFoundError(f"配置文件不存在: {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_settings() -> dict[str, Any]:
    """获取全局设置"""
    return load_yaml("settings.yaml")


def get_sources() -> dict[str, Any]:
    """获取信息源配置"""
    return load_yaml("sources.yaml")


def get_scoring() -> dict[str, Any]:
    """获取打分配置"""
    return load_yaml("scoring.yaml")


def get_env(key: str, default: str = "") -> str:
    """获取环境变量"""
    return os.getenv(key, default)
