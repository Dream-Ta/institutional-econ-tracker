# -*- coding: utf-8 -*-
"""数据获取层：Crossref 公开 API + 模拟数据双通道。

对外只暴露一个函数：
    fetch_latest() -> list[dict]
config.USE_MOCK 决定走哪条通道，返回的字典结构完全一致，
下游（存储 / 提炼 / 页面）不需要关心数据从哪来。
"""
import json
import re
from datetime import date, timedelta

import requests

import config

# 只取需要的字段，响应更小、解析更快
_SELECT = "DOI,title,author,container-title,published,abstract,URL"
_TIMEOUT = 20  # 秒


def _clean_abstract(raw: str) -> str:
    """Crossref 的摘要常带 JATS XML 标签（<jats:p> 等），统一洗成纯文本。"""
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", text).strip()


def _parse_date(item: dict) -> str:
    """取发表日期，缺月/日时补 01，保证 'YYYY-MM-DD' 可排序。"""
    parts = (item.get("published") or {}).get("date-parts") or [[]]
    nums = parts[0] if parts else []
    if not nums or not nums[0]:
        return ""
    year = nums[0]
    month = nums[1] if len(nums) > 1 else 1
    day = nums[2] if len(nums) > 2 else 1
    return f"{year:04d}-{month:02d}-{day:02d}"


def _parse_item(item: dict) -> dict:
    """把一条 Crossref 原始记录转成统一文献字典（四要素留空，交给提炼层）。"""
    authors = "; ".join(
        f"{a.get('given', '')} {a.get('family', '')}".strip()
        for a in (item.get("author") or [])
    )
    return {
        "doi": (item.get("DOI") or "").strip().lower(),
        "title": (item.get("title") or [""])[0],
        "authors": authors,
        "journal": (item.get("container-title") or [""])[0],
        "pub_date": _parse_date(item),
        "abstract": _clean_abstract(item.get("abstract", "")),
        "url": item.get("URL", ""),
        "research_question": "",
        "method": "",
        "conclusion": "",
        "contribution": "",
        "keywords": "",
        "source": "crossref",
    }


def _is_relevant(paper: dict) -> bool:
    """两级相关性过滤（在标题+摘要上判断）：
    1. 命中强特征短语（如 transaction cost）→ 直接通过；
    2. 只命中弱特征词（institutional 等有歧义）→ 还须有经济语境词、
       且不含教育/医疗语境词，排除"教育机构""医院机构"这类误命中。
    """
    text = (paper["title"] + " " + paper["abstract"]).lower()
    if any(kw in text for kw in config.RELEVANCE_STRONG):
        return True
    if any(kw in text for kw in config.RELEVANCE_WEAK):
        has_econ = any(w in text for w in config.ECON_CONTEXT)
        has_exclude = any(w in text for w in config.EXCLUDE_CONTEXT)
        return has_econ and not has_exclude
    return False


def fetch_crossref(limit: int | None = None, errors: list | None = None) -> list[dict]:
    """三段式：拉候选池 → 本地关键词过滤 → 按日期倒序取最新 limit 条。

    Crossref 的 query 匹配很宽松（词出现在任何元数据字段都算命中），
    所以每个检索词多拉一些候选，再在本地做相关性把关。
    errors：可选的错误收集列表，调用方传入后即可拿到失败原因（用于页面提示）。
    """
    if limit is None:
        limit = config.FETCH_ROWS
    pool_size = max(20, limit)  # 每个检索词的候选池

    seen: set[str] = set()
    candidates: list[dict] = []
    # 日期窗口：最近 LOOKBACK_DAYS 天 ~ 今天。
    # Crossref 里存在出版商误登记的未来日期（如 2115 年），必须用窗口排除。
    today = date.today()
    date_from = today - timedelta(days=config.LOOKBACK_DAYS)
    for term in config.QUERY_TERMS:
        params = {
            "query": term,
            "sort": "published",
            "order": "desc",
            "rows": pool_size,
            "filter": (
                "type:journal-article,"
                f"from-pub-date:{date_from.isoformat()},"
                f"until-pub-date:{today.isoformat()}"
            ),
            "select": _SELECT,
            "mailto": config.CROSSREF_MAILTO,  # 礼貌池，限速更宽松
        }
        try:
            resp = requests.get(config.CROSSREF_API, params=params, timeout=_TIMEOUT)
            resp.raise_for_status()
            items = resp.json()["message"]["items"]
        except (requests.RequestException, ValueError, KeyError) as e:
            print(f"[fetcher] 检索词 '{term}' 拉取失败：{e}")
            if errors is not None:
                errors.append(f"{term}: {e}")
            continue  # 单个词失败不影响其他词

        for item in items:
            p = _parse_item(item)
            key = p["doi"] or p["title"].lower()
            if key and key not in seen and _is_relevant(p):
                seen.add(key)
                candidates.append(p)

    candidates.sort(key=lambda p: p["pub_date"], reverse=True)
    return candidates[:limit]


def fetch_mock() -> list[dict]:
    """读取本地模拟数据，字段结构与真实通道一致。"""
    return json.loads(config.MOCK_DATA_PATH.read_text(encoding="utf-8"))


def fetch_latest() -> list[dict]:
    """统一入口：按开关选数据源。"""
    if config.USE_MOCK:
        return fetch_mock()
    return fetch_crossref()
