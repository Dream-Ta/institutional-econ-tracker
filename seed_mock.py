# -*- coding: utf-8 -*-
"""把模拟数据灌入数据库的小脚本，也用来验证去重是否生效。

用法：python seed_mock.py
跑两遍，第二遍应该显示"新增 0 条"——这就是去重在工作。
"""
import json

import config
import storage


def main():
    storage.init_db()
    papers = json.loads(config.MOCK_DATA_PATH.read_text(encoding="utf-8"))

    new = sum(storage.insert_paper(p) for p in papers)
    print(f"读取模拟文献 {len(papers)} 条，本次新增 {new} 条，"
          f"重复跳过 {len(papers) - new} 条，库内共 {storage.count_papers()} 条。")


if __name__ == "__main__":
    main()
