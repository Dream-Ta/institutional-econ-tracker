# -*- coding: utf-8 -*-
"""展示层：Streamlit 网页。

运行方式（在项目目录下）：
    python -m streamlit run app.py

功能：文献列表 + 五要素卡片 + 新增标记 + 筛选（关键词/年份/来源）+ 一键更新。
"""
from datetime import datetime, timedelta
import json

import streamlit as st

import config
import storage
import summarizer
import updater

st.set_page_config(page_title="制度经济学文献追踪", page_icon="📚", layout="wide")

storage.init_db()

# 云端部署首次运行时库是空的：自动灌入模拟数据并补齐缺失要素。
# 本地库已有数据时此段不产生任何影响。
if storage.count_papers() == 0:
    for _m in json.loads(config.MOCK_DATA_PATH.read_text(encoding="utf-8")):
        if storage.insert_paper(_m):
            _result = summarizer.summarize(_m)
            # 只补空缺字段，不覆盖模拟数据自带的中文要素
            _patch = {f: _result[f] for f in summarizer.SUMMARY_FIELDS
                      if not (_m.get(f) or "").strip()}
            storage.update_summary(_m["doi"], _patch)


def is_new(p: dict) -> bool:
    """first_seen 在 24 小时内视为'新增'。"""
    try:
        seen = datetime.strptime(p["first_seen"], "%Y-%m-%d %H:%M:%S")
        return datetime.now() - seen < timedelta(hours=24)
    except (ValueError, KeyError):
        return False


# ---------- 侧边栏上半：立即更新 ----------
with st.sidebar:
    st.header("🔄 立即更新")
    if st.button("从 Crossref 拉取最新文献", use_container_width=True):
        with st.spinner("抓取 → 去重 → 提炼 → 入库…"):
            result = updater.run_update()

        # 按结果分三种提示，网络失败只提示、不崩溃
        if result["errors"] and result["fetched"] == 0:
            st.error("Crossref 连接失败，请检查网络后重试。已入库数据不受影响。")
            with st.expander("错误详情"):
                st.code("\n".join(result["errors"]))
        elif result["new"] == 0:
            st.info("暂无新增文献")
        else:
            st.success(f"更新完成：新增 {result['new']} 篇"
                       f"（拉取 {result['fetched']} 篇，重复已自动跳过）")
        if result["errors"] and result["fetched"] > 0:
            st.warning("部分检索词拉取失败，本次结果可能不完整")
    st.caption("更新始终走真实 Crossref；库内模拟数据保留不动。")
    st.divider()

# 按钮执行完再读库，页面自然显示最新数据
papers = storage.get_papers()

# ---------- 侧边栏下半：数据概况 + 筛选 ----------
with st.sidebar:
    st.header("📡 数据概况")
    mock_n = sum(p["source"] == "mock" for p in papers)
    real_n = len(papers) - mock_n
    st.metric("库内文献总数", len(papers))
    st.caption(f"🧪 模拟 {mock_n} 条 · 🌐 Crossref {real_n} 条")
    st.metric("近 24 小时新增", sum(is_new(p) for p in papers))
    st.caption("🆕 = 最近 24 小时首次入库的文献，体现持续追踪。")
    st.divider()

    st.header("🔍 筛选")
    kw = st.text_input("关键词（搜标题/摘要/关键词）", "")
    years = sorted({p["pub_date"][:4] for p in papers if p["pub_date"]}, reverse=True)
    year = st.selectbox("年份", ["全部"] + years)
    source = st.selectbox("数据来源", ["全部", "模拟", "Crossref"])
    st.divider()
    st.caption("课程作业 MVP · Python + Streamlit + Crossref")


def match(p: dict) -> bool:
    """三个筛选条件依次判断，全部满足才显示。"""
    if kw.strip():
        text = (p["title"] + " " + p["abstract"] + " " + (p.get("keywords") or "")).lower()
        if kw.strip().lower() not in text:
            return False
    if year != "全部" and p["pub_date"][:4] != year:
        return False
    if source == "模拟" and p["source"] != "mock":
        return False
    if source == "Crossref" and p["source"] != "crossref":
        return False
    return True


filtered = [p for p in papers if match(p)]

# ---------- 主区：文献列表 ----------
st.title("📚 制度经济学最新文献追踪")
st.caption("自动抓取 → 去重入库 → AI 提炼五要素（研究问题 / 方法 / 结论 / 制度经济学贡献 / 关键词）")

if not papers:
    st.info("数据库为空。请先运行 `python seed_mock.py` 灌入模拟数据。")
    st.stop()

st.caption(f"当前显示 {len(filtered)} / {len(papers)} 条")
if not filtered:
    st.info("没有符合筛选条件的文献，试试放宽条件。")
    st.stop()

FOUR_FIELDS = [
    ("🎯 研究问题", "research_question"),
    ("🔬 研究方法", "method"),
    ("📌 主要结论", "conclusion"),
    ("🏛️ 制度经济学贡献", "contribution"),
]

for p in filtered:
    with st.container(border=True):
        # 标题行：新增标记 + 数据来源标记
        badges = ""
        if is_new(p):
            badges += " 🆕"
        badges += " 🧪模拟" if p["source"] == "mock" else " 🌐Crossref"
        st.markdown(f"#### {p['title']}{badges}")
        st.caption(f"{p['journal'] or '期刊未知'} · {p['pub_date'] or '日期未知'} · {p['authors'] or '作者未知'}")

        # 四要素：两列两行
        col1, col2 = st.columns(2)
        for i, (label, key) in enumerate(FOUR_FIELDS):
            col = col1 if i % 2 == 0 else col2
            with col:
                st.markdown(f"**{label}**")
                # 提炼后字段要么是摘录内容、要么是原因说明；只有还没跑提炼脚本才为空
                st.write(p[key] if p[key] else "尚未提炼：请先运行 python summarize_run.py")

        # 关键词单独一行
        st.markdown("**🔑 关键词**")
        st.write(p.get("keywords") or "尚未提炼：请先运行 python summarize_run.py")

        with st.expander("查看原始摘要与链接"):
            st.write(p["abstract"] or "（Crossref 未提供摘要）")
            st.markdown(f"DOI: `{p['doi']}` · [原文链接]({p['url']}) · 首次入库: {p['first_seen']}")
