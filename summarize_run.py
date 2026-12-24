# -*- coding: utf-8 -*-
"""批量提炼脚本：给库内所有"要素不全"的文献补上五要素。

用法（在项目目录下）：
    python summarize_run.py

特点：
- 只补空缺字段，已填好的（比如模拟数据的中文四要素）不会被覆盖；
- 提炼不出来的字段会写入原因说明，网页上不再显示"待提炼"；
- 可反复运行，第二次应显示"处理 0 篇"。
"""
import storage
import summarizer


def main():
    storage.init_db()  # 顺带完成老库升级（自动补 keywords 列）
    papers = storage.get_papers()
    changed = 0

    for p in papers:
        # 找出这篇文献还缺哪些要素
        missing = [f for f in summarizer.SUMMARY_FIELDS if not (p.get(f) or "").strip()]
        if not missing:
            continue  # 五要素齐全，跳过

        result = summarizer.summarize(p)          # 规则式提炼（不调大模型）
        patch = {f: result[f] for f in missing}   # 只回填缺的字段
        storage.update_summary(p["doi"], patch)
        changed += 1

        # 统计真正提炼成功的项（排除两种"无法提炼"说明）
        ok = sum(1 for v in patch.values()
                 if v not in (summarizer.NO_ABSTRACT, summarizer.NOT_FOUND))
        print(f"[处理] {p['title'][:60]} | 补 {len(patch)} 项，成功提炼 {ok} 项")

    print(f"完成：处理 {changed} 篇，跳过 {len(papers) - changed} 篇（要素已齐全），"
          f"库内共 {storage.count_papers()} 条。")


if __name__ == "__main__":
    main()
