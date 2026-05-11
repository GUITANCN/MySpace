# 🎯 AI 选题池自动化系统

> AI 一人公司内容工作流 · 模块 1

每日自动抓取全网 AI 领域信息，用 Claude 智能打分筛选，输出 Top 5 高价值选题，推送到你面前。

**让你每天只需 10 分钟，就能掌握最值得写的选题。**

---

## 🏗️ 系统架构

```
信息源（RSS） → 抓取+筛选 → AI 打分 → 存储输出 → 推送通知
                                                    ↓
                                           你：审阅 → 决策 → 创作
```

### 核心流程

1. **信息抓取**：从 10+ 个 RSS 源（HackerNews、Reddit、Product Hunt、少数派等）并发抓取
2. **关键词筛选**：按 AI 关键词过滤 + 排除噪音 + 去重 + 过滤过期内容
3. **AI 打分**：Claude 按 4 个维度打分（新颖度、中国用户相关度、深度写作潜力、爆款潜力）
4. **存储输出**：生成每日选题报告（Markdown/JSON），按日期归档
5. **推送通知**：飞书/企业微信 webhook 推送 Top 5 选题到手机

---

## 🚀 快速开始

### 1. 环境准备

```bash
# Python 3.10+
python --version

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 Anthropic API Key
```

### 2. 配置

核心配置文件在 `config/` 目录：

| 文件 | 作用 |
|------|------|
| `sources.yaml` | 信息源列表、关键词筛选规则 |
| `scoring.yaml` | 打分维度、权重、人设上下文 |
| `settings.yaml` | LLM 模型、通知渠道、存储、调度配置 |

**最小配置**：只需在 `.env` 中填入 `ANTHROPIC_API_KEY` 即可运行。

### 3. 运行

```bash
# 手动执行一次（推荐首次使用）
python main.py run

# 查看最新选题
python main.py latest

# 启动定时调度（每天 7:30 自动执行）
python main.py schedule
```

---

## 📁 项目结构

```
ai-topic-pool/
├── main.py                 # 入口文件
├── requirements.txt        # Python 依赖
├── .env.example           # 环境变量模板
├── .gitignore
├── config/
│   ├── sources.yaml       # 信息源配置
│   ├── scoring.yaml       # 打分配置
│   └── settings.yaml      # 全局配置
├── src/
│   ├── __init__.py
│   ├── config_loader.py   # 配置加载器
│   ├── logger.py          # 日志配置
│   ├── models.py          # 数据模型
│   ├── rss_fetcher.py     # RSS 抓取模块
│   ├── scorer.py          # AI 打分模块
│   ├── storage.py         # 存储输出模块
│   ├── notifier.py        # 推送通知模块
│   └── scheduler.py       # 定时调度 + 流水线编排
├── output/                # 每日选题输出
│   └── 2026-05-11_topics.md
└── logs/                  # 运行日志
    └── topic_pool.log
```

---

## ⚙️ 配置详解

### 添加信息源

编辑 `config/sources.yaml`：

```yaml
rss_sources:
  - name: "你的新源"
    url: "https://example.com/feed.xml"
    category: "ai_specific"  # ai_specific / tech_news / new_products / official_blog / chinese_tech / open_source
    enabled: true
    language: "en"  # en / zh
```

### 调整打分维度

编辑 `config/scoring.yaml`：

```yaml
scoring_dimensions:
  - name: "novelty"
    description: "新颖度描述..."
    weight: 0.25  # 各维度权重之和应为 1.0
```

### 开启飞书通知

1. 在飞书群中添加「自定义机器人」
2. 复制 webhook URL
3. 在 `.env` 中设置：`FEISHU_WEBHOOK_URL=https://open.feishu.cn/...`
4. 在 `config/settings.yaml` 中设置 `feishu.enabled: true`

### 开启企业微信通知

1. 在企业微信群中添加「群机器人」
2. 复制 webhook URL
3. 在 `.env` 中设置：`WECOM_WEBHOOK_URL=https://qyapi.weixin.qq.com/...`
4. 在 `config/settings.yaml` 中设置 `wecom.enabled: true`

---

## 🔧 部署方式

### 方式一：本地 cron（最简单）

```bash
# 编辑 crontab
crontab -e

# 添加：每天 7:30 执行
30 7 * * * /path/to/python /path/to/ai-topic-pool/main.py run >> /path/to/logs/cron.log 2>&1
```

### 方式二：内置调度器

```bash
# 前台运行（测试用）
python main.py schedule

# 后台运行（生产用）
nohup python main.py schedule > logs/scheduler.log 2>&1 &
```

### 方式三：GitHub Actions（免费，推荐）

创建 `.github/workflows/topic-pool.yml`：

```yaml
name: Daily Topic Pool
on:
  schedule:
    - cron: '30 23 * * *'  # UTC 时间，对应北京时间 7:30
  workflow_dispatch:  # 支持手动触发

jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r ai-topic-pool/requirements.txt
      - run: python ai-topic-pool/main.py run
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          FEISHU_WEBHOOK_URL: ${{ secrets.FEISHU_WEBHOOK_URL }}
      - uses: actions/upload-artifact@v4
        with:
          name: daily-topics
          path: ai-topic-pool/output/
```

---

## 💰 成本估算

| 项目 | 费用 |
|------|------|
| Claude API（每日 1 次调用，约 2000 tokens） | ~$0.02/天 ≈ ¥4.5/月 |
| 飞书/企业微信通知 | 免费 |
| GitHub Actions 调度 | 免费（公开仓库） |
| **月总计** | **< ¥5** |

---

## 🗺️ 后续规划

- [ ] 模块 2：内容生成半自动化管线
- [ ] 模块 3：素材库 & 知识沉淀
- [ ] 模块 4：发布调度
- [ ] 模块 5：数据复盘 & 策略优化
- [ ] 模块 6：私域引流 & 评论管理

---

## 📝 使用建议

**每天早上 8:30 的 10 分钟工作流**：

1. 收到推送 → 打开每日选题报告
2. 快速浏览 5 条选题 + AI 建议的角度
3. 标记 1-2 个今天要写的选题
4. 脑中酝酿你的独特视角（真实经验、代码实操）
5. 晚上 20:00 进入创作时段时，选题已经就绪

**让 AI 做信息搜集和初筛，你专注于输出独特价值。**
