# -*- coding: utf-8 -*-
"""AI 提炼层：从摘要中提炼五要素（研究问题/方法/结论/制度经济学贡献/关键词）。

当前为【规则式实现】：不联网、不调大模型、零额外依赖。
原理很简单——英文学术摘要的句式高度套路化：
    研究问题常出现在 "This paper asks / We examine / whether..." 这类句子里
    方法常出现在 "Using / panel data / regression..." 这类句子里
    结论常出现在 "We find / Results show..." 这类句子里
    贡献常出现在 "contribute / extend / shed light..." 这类句子里
按这些"信号词"定位句子，原样摘出，绝不编造。
定位不到就如实写"信息不足"，摘要缺失就写"摘要未提供"。

以后接入大模型：只需实现 summarize_llm()，把 config.SUMMARY_ENGINE 改成 "llm"，
其他所有代码一行都不用动。
"""
import re

import config

# 五要素字段名（与数据库列名一致）
SUMMARY_FIELDS = ["research_question", "method", "conclusion", "contribution", "keywords"]

# 两种"提炼不出来"的如实说明（网页上直接显示原因，不显示"待提炼"）
NO_ABSTRACT = "摘要未提供，暂无法提炼"
NOT_FOUND = "摘要信息不足，规则暂未定位到该项（接入大模型后可改善）"

# 各类句子的信号词（全部小写匹配）
_QUESTION_HINTS = [
    "this paper asks", "we ask", "this study examines", "we examine",
    "this paper examines", "we study", "this study investigates",
    "we investigate", "this paper investigates", "we explore",
    "this paper explores", "this paper studies", "whether", "why do",
    "how do", "does ", "we aim", "the aim",
    # 结构化摘要（Emerald 等出版社）的小节标签
    "purpose", "this study aims", "this paper aims",
]
_METHOD_HINTS = [
    "using", "difference-in-differences", "panel", "regression", "survey",
    "case study", "experiment", "survival analysis", "structural model",
    "we estimate", "we build", "data from", "dataset", "empirical", "model",
    "design/methodology", "methodology", "we use", "this study uses",
]
_FINDING_HINTS = [
    "we find", "we show", "results show", "results indicate", "we document",
    "find that", "our results", "suggest that", "demonstrate that",
    "is associated with", "increases", "reduces",
    "findings",  # 结构化摘要的 Findings 小节
]
_CONTRIB_HINTS = [
    "contribute", "contribution", "extend", "shed light", "add to the",
    "implication", "highlight", "theory", "literature", "policy",
    "originality",  # 结构化摘要的 Originality/value 小节
]


def _split_sentences(abstract: str) -> list[str]:
    """按句号/问号/叹号切句（够用的简化版，不处理缩写等边角情况）。"""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract.strip()) if s.strip()]


def _pick_sentence(sentences: list[str], hints: list[str]) -> str:
    """返回第一句命中信号词的句子；没有就返回空串（绝不编造）。"""
    for s in sentences:
        low = s.lower()
        if any(h in low for h in hints):
            return s
    return ""


def _extract_keywords(text: str) -> str:
    """关键词 = 命中的领域词表（复用 config 里的相关性词表），最多 6 个。"""
    low = text.lower()
    kws: list[str] = []
    for group in (config.RELEVANCE_STRONG, config.RELEVANCE_WEAK, config.ECON_CONTEXT):
        for k in group:
            if k in low and k not in kws:
                kws.append(k)
    return "; ".join(kws[:6])


def summarize_rules(paper: dict) -> dict:
    """规则式提炼：输入文献字典，输出五要素字典。"""
    abstract = (paper.get("abstract") or "").strip()
    # 摘要缺失：五项全部如实说明，不编内容
    if not abstract:
        return {f: NO_ABSTRACT for f in SUMMARY_FIELDS}

    sents = _split_sentences(abstract)
    # 研究问题：优先找问句信号词；找不到就退而取首句（首句通常点题，仍是原文摘录）
    rq = _pick_sentence(sents, _QUESTION_HINTS) or (sents[0] if sents else "")
    method = _pick_sentence(sents, _METHOD_HINTS)
    conclusion = _pick_sentence(sents, _FINDING_HINTS)
    # 贡献两级选句：优先 Originality/contribute 等强信号，
    # 避免结构化摘要里靠前的 "Research limitations/implications" 段被误选
    contribution = _pick_sentence(
        sents, ["originality", "contribute", "contribution", "extend", "shed light"]
    ) or _pick_sentence(sents, _CONTRIB_HINTS)
    keywords = _extract_keywords(paper.get("title", "") + " " + abstract)

    return {
        "research_question": rq or NOT_FOUND,
        "method": method or NOT_FOUND,
        "conclusion": conclusion or NOT_FOUND,
        "contribution": contribution or NOT_FOUND,
        "keywords": keywords or NOT_FOUND,
    }


def summarize_llm(paper: dict) -> dict:
    """【预留接口】大模型提炼，当前未启用（没有 API key）。

    以后接入时在这里实现，建议做法：
    1. 在 config.py 加 LLM_API_KEY / LLM_MODEL 等配置；
    2. 用如下提示词调用任意大模型 API（豆包/DeepSeek/智谱等均可）：
       "你是制度经济学研究助理。请阅读下面这篇论文的标题和摘要，
        输出 JSON，含五个键：research_question / method / conclusion /
        contribution / keywords，值用中文，各不超过 60 字。
        摘要缺失或信息不足的键，值写'摘要未提供，暂无法提炼'，禁止编造。
        标题：{title}  摘要：{abstract}"
    3. 解析返回的 JSON 并返回（键名与 SUMMARY_FIELDS 一致）；
    4. 把 config.SUMMARY_ENGINE 改为 "llm" 即可全站生效。
    """
    raise NotImplementedError(
        "大模型引擎尚未接入（当前无 API key）。"
        "请在 summarizer.py 的 summarize_llm() 中实现，并保持 SUMMARY_ENGINE='rules' 使用规则版。"
    )


def summarize(paper: dict) -> dict:
    """统一入口：按 config.SUMMARY_ENGINE 选引擎，下游只认这一个函数。"""
    if config.SUMMARY_ENGINE == "llm":
        return summarize_llm(paper)
    return summarize_rules(paper)
