# -*- coding: utf-8 -*-
"""定时更新：最简单的循环版，单独开一个终端挂着即可。

用法（在项目目录下）：
    python scheduler.py

每隔 config.UPDATE_INTERVAL_HOURS 小时执行一次完整更新管道。
按 Ctrl+C 停止。单轮失败只打印原因，不会退出，下一轮照常执行。

更正式的替代方案（README 有说明）：用 Windows「任务计划程序」
定时调用 `python updater.py`，不需要一直开着终端。
"""
import time
from datetime import datetime

import config
import updater

print(f"定时更新已启动：每 {config.UPDATE_INTERVAL_HOURS} 小时更新一次，Ctrl+C 停止。")
while True:
    try:
        r = updater.run_update()
        print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] "
              f"拉取 {r['fetched']} 条，新增 {r['new']} 条，错误 {len(r['errors'])} 个")
    except Exception as e:  # 任何意外都不让循环挂掉
        print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] 本轮更新失败：{e}")
    time.sleep(config.UPDATE_INTERVAL_HOURS * 3600)
