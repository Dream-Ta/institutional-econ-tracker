# -*- coding: utf-8 -*-
"""全局配置：所有可调参数集中在这里，方便演示时现场切换。"""
from pathlib import Path

BASE_DIR = Path(__file__).parent

# ===== 数据源开关 =====
# True  = 使用本地模拟数据（断网也能演示）
# False = 调用真实 Crossref API（第 2 步接入）
USE_MOCK = True

MOCK_DATA_PATH = BASE_DIR / "data" / "mock_papers.json"
DB_PATH = BASE_DIR / "data" / "papers.db"

# ===== Crossref 真实接口参数（第 2 步启用）=====
# Crossref 建议带上邮箱进入"礼貌池"，限速更宽松；交作业前换成自己的邮箱
CROSSREF_MAILTO = "your_email@example.com"
CROSSREF_API = "https://api.crossref.org/works"
FETCH_ROWS = 30          # 每次抓取条数
LOOKBACK_DAYS = 365      # 只取最近 N 天发表的文献（排除出版商误登记的未来日期脏数据）
# 本地相关性过滤（两级）：
# 1) 强特征短语：命中即通过，基本无歧义
RELEVANCE_STRONG = [
    "institutional economics", "institutional quality", "institutional change",
    "institutional framework", "institutional environment", "institutional voids",
    "institutional arrangement", "property right", "transaction cost",
    "contract enforcement", "rule of law", "governance quality", "commons governance",
]
# 2) 弱特征词：institution 有歧义（也指"机构/院校"），须同时满足经济语境、排除教育医疗语境
RELEVANCE_WEAK = ["institutional", "institutions", "governance"]
ECON_CONTEXT = [
    "economic", "economy", "market", "firm", "growth", "investment",
    "entrepreneur", "trade", "finance", "productivity", "transaction",
]
EXCLUDE_CONTEXT = [
    "education", "teaching", "pedagogical", "curriculum", "students",
    "hospital", "clinical", "patients", "nursing", "antibiotic",
]
QUERY_TERMS = [          # 制度经济学检索词组合
    "institutional economics",
    "new institutional economics",
    "property rights institutions",
    "transaction costs",
    "institutions and economic growth",
]

# ===== 定时更新 =====
UPDATE_INTERVAL_HOURS = 6   # 后台定时抓取间隔

# ===== AI 提炼引擎 =====
# "rules" = 规则式提炼（无需 API key，当前使用）
# "llm"   = 大模型提炼（预留：需在 summarizer.py 的 summarize_llm 中接入 API）
SUMMARY_ENGINE = "rules"
LLM_API_KEY = ""            # 预留：填入大模型服务的 key
LLM_MODEL = ""              # 预留：模型名
