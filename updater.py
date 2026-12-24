# -*- coding: utf-8 -*-
"""更新管道：把「抓取 → 去重 → 提炼 → 入库」串成一个函数。

页面按钮、定时脚本都调用同一个 run_update()，保证行为一致。
注意：更新始终走真实 Crossref（不受 USE_MOCK 影响），
模拟数据只是保留在库里用于演示，不会被删除。
"""
import fetcher
import storage
import summarizer


def run_update() -> dict:
    """执行一次完整更新，返回统计结果（任何失败都不会抛异常崩掉页面）。

    返回：{"fetched": 拉取条数, "new": 新增条数, "errors": 错误信息列表}
    """
    storage.init_db()
    errors: list[str] = []

    # 1. 从 Crossref 拉取最新文献（fetcher 内部已做日期窗口 + 相关性过滤）
    try:
        papers = fetcher.fetch_crossref(errors=errors)
    except Exception as e:  # 兜底：任何意外都转成错误信息，不让页面崩溃
        return {"fetched": 0, "new": 0, "errors": [str(e)]}

    # 2. 逐条入库：DOI 主键自动去重，只有真正的新文献才做提炼
    new = 0
    for p in papers:
        if storage.insert_paper(p):          # True = 新文献；False = 重复跳过
            summary = summarizer.summarize(p)  # 3. 规则式提炼五要素
            storage.update_summary(p["doi"], summary)
            new += 1

    return {"fetched": len(papers), "new": new, "errors": errors}


if __name__ == "__main__":
    # 也可以命令行手动跑一次：python updater.py
    # （Windows 任务计划程序定时调用这条命令即可实现系统级定时更新）
    print(run_update())
