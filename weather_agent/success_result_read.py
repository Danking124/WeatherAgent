
# -*- coding: utf-8 -*-
"""
解析天气穿搭日志（每批 N 条，共 3 批，由 [run x/3] exit_code 分隔），
按行序号对齐 run1/run2/run3，输出区间归属对比表。
纯标准库，无 pandas / tabulate 依赖，Windows 可直接运行。

用法: python parse_weather_runs.py success.log
"""
import re
import sys

def rng(t):
    """温度 -> 区间归属（按穿搭理由里的分档逻辑）"""
    if t < 5:      return "T<5"
    elif t < 15:   return "5≤T<15"
    elif t < 22:   return "15≤T<22"
    elif t <= 30:  return "22≤T≤30"
    else:          return "T>30"

def parse(log_text):
    lines = log_text.splitlines()
    # 城市/日期行
    city_re = re.compile(r'==== 日期：(.*?)\s+城市：(.*?)\s*=+')
    # 关键：白天温度可能为负，日志里分隔符与负号同为 "-"，用 (-?\d+)-(-?\d+) 正确拆分
    temp_re = re.compile(r'day_temp/night_temp:(-?\d+)-(-?\d+)')
    # run 标记出现在每批末尾
    exit_re = re.compile(r'\[run\s+(\d+)/\d+\]\s*exit_code')

    cur = None       # (city, date)
    pending = []     # 当前批累积的条目 [((city,date),day,night), ...]
    runs = {}        # {run编号: [条目...]}

    for ln in lines:
        m = city_re.search(ln)
        if m:
            cur = (m.group(2).strip(), m.group(1).strip())
            continue
        m = temp_re.search(ln)
        if m and cur:
            pending.append((cur, int(m.group(1)), int(m.group(2))))
            continue
        m = exit_re.search(ln)
        if m:
            # 遇到标记：把这之前攒的条目整体打上该批编号
            runs[int(m.group(1))] = pending[:]
            pending = []
    return runs

def to_markdown(runs):
    run_ids = sorted(runs.keys())
    maxrows = max((len(v) for v in runs.values()), default=0)
    header = ["序号", "城市/日期"] + [f"run{r} 温度" for r in run_ids] \
                                + [f"run{r} 区间归属" for r in run_ids]
    rows = []
    for i in range(maxrows):
        # 城市/日期以第一批为准（三批顺序一致）
        base = runs[run_ids[0]][i][0] if i < len(runs[run_ids[0]]) else ("", "")
        cd = f"{base[0]}/{base[1]}"
        temps, ranges = [], []
        for r in run_ids:
            if i < len(runs[r]):
                _, d, n = runs[r][i]
                temps.append(f"{d} - {n}")          # 温度分隔符：/ 改为 -
                ranges.append(f"白{rng(d)}/夜{rng(n)}")
            else:
                temps.append("—"); ranges.append("—")
        rows.append([str(i + 1), cd] + temps + ranges)

    out = ["| " + " | ".join(header) + " |",
           "| " + " | ".join(["---"] * len(header)) + " |"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "./result/success.log"
    with open(path, encoding="utf-8") as f:
        log = f.read()
    runs = parse(log)
    print(to_markdown(runs))