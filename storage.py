# -*- coding: utf-8 -*-
"""存储层：SQLite 单文件数据库，DOI 主键去重，记录首次入库时间。

对外只暴露 4 个函数，其他模块不需要知道 SQL 细节：
    init_db()            建表（幂等，可反复调用）
    insert_paper(paper)  插入一条文献，重复自动忽略；返回是否为新文献
    get_papers()         取出全部文献（按出版日期倒序）
    count_papers()       当前库存量
"""
import hashlib
import sqlite3
from datetime import datetime

import config

# 文献统一字段（fetcher / summarizer / app 都按这个字典结构传递）
FIELDS = [
    "doi", "title", "authors", "journal", "pub_date", "abstract", "url",
    "research_question", "method", "conclusion", "contribution", "keywords",
    "source",
]


def _connect():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row  # 查询结果可按列名取值
    return conn


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                doi               TEXT PRIMARY KEY,   -- 去重的核心：唯一键
                title             TEXT NOT NULL,
                authors           TEXT DEFAULT '',
                journal           TEXT DEFAULT '',
                pub_date          TEXT DEFAULT '',
                abstract          TEXT DEFAULT '',
                url               TEXT DEFAULT '',
                research_question TEXT DEFAULT '',
                method            TEXT DEFAULT '',
                conclusion        TEXT DEFAULT '',
                contribution      TEXT DEFAULT '',
                keywords          TEXT DEFAULT '',    -- 关键词（第 4 步新增）
                source            TEXT DEFAULT 'crossref',  -- mock / crossref
                first_seen        TEXT NOT NULL       -- 首次入库时间，用于标"新增"
            )
        """)
        # 老库自动升级：如果建库时还没有 keywords 列，就补上（幂等）
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(papers)")]
        if "keywords" not in cols:
            conn.execute("ALTER TABLE papers ADD COLUMN keywords TEXT DEFAULT ''")


def _make_key(paper: dict) -> str:
    """有 DOI 用 DOI；没有就用 标题+年份 的哈希兜底，保证也能去重。"""
    doi = (paper.get("doi") or "").strip().lower()
    if doi:
        return doi
    raw = (paper.get("title", "") + paper.get("pub_date", "")[:4]).lower()
    return "hash:" + hashlib.md5(raw.encode("utf-8")).hexdigest()


def insert_paper(paper: dict) -> bool:
    """插入一条文献。已存在则忽略，返回 False；新文献返回 True。"""
    key = _make_key(paper)
    row = {f: (paper.get(f) or "") for f in FIELDS}
    row["doi"] = key
    row["first_seen"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        cur = conn.execute("""
            INSERT OR IGNORE INTO papers
                (doi, title, authors, journal, pub_date, abstract, url,
                 research_question, method, conclusion, contribution, keywords,
                 source, first_seen)
            VALUES
                (:doi, :title, :authors, :journal, :pub_date, :abstract, :url,
                 :research_question, :method, :conclusion, :contribution, :keywords,
                 :source, :first_seen)
        """, row)
        return cur.rowcount > 0


def update_summary(doi: str, fields: dict):
    """把提炼结果回填到已有文献（只允许更新五要素字段，防止误改其他列）。"""
    allowed = {"research_question", "method", "conclusion", "contribution", "keywords"}
    patch = {k: v for k, v in fields.items() if k in allowed}
    if not patch:
        return
    sql = "UPDATE papers SET " + ", ".join(f"{k} = :{k}" for k in patch) + " WHERE doi = :doi"
    patch["doi"] = doi
    with _connect() as conn:
        conn.execute(sql, patch)


def get_papers() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM papers ORDER BY pub_date DESC, first_seen DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def count_papers() -> int:
    with _connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
