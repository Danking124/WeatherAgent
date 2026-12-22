#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在命令行直接打印「日期/城市」全量明细表 + 底部总体统计(均值/标准差/方差)。
不生成任何文件，结果只输出到终端(cmd)。

用法：
    python extract_dai_table.py                 # 用脚本里的默认路径 INPUT_FILE
    python extract_dai_table.py 你的日志.txt     # 临时指定别的文件(可选)

只想换输入文件时：改下面这一行 INPUT_FILE 即可，其它不用动。
"""
import re
import sys
import os

# ========== 只需要改这里：把路径换成你的日志文件 ==========
INPUT_FILE = r"DAI_Age.txt"
# =========================================================

NUM_COLS = ["天气接口(ms)", "AI访问(s)", "总计(s)", "prompt", "completion", "total"]
KEY = "日期/城市"
INT_COLS = {"prompt", "completion", "total"}


def extract(path):
    """按「日期：X 城市：Y」标题行切块，逐块提取 3 个耗时 + 3 个 token。"""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    pat = re.compile(r"(今天|明天|后天)[^。\n]*?(上海|北京|广州|深圳|杭州|成都)")
    hits = list(pat.finditer(content))
    rows = []
    for idx, h in enumerate(hits):
        start = h.start()
        end = hits[idx + 1].start() if idx + 1 < len(hits) else len(content)
        body = content[start:end]

        weather = re.search(r"天气接口.*?([\d.]+)\s*毫秒", body)
        ai = re.search(r"AI访问消耗时间[：:]\s*([\d.]+)", body)
        total = re.search(r"总计消耗时间[：:]\s*([\d.]+)", body)
        pt = re.search(r"prompt_tokens?[：:]\s*(\d+)", body)
        ct = re.search(r"completion_tokens?[：:]\s*(\d+)", body)
        tt = re.search(r"total_tokens?[：:]\s*(\d+)", body)

        def fnum(mo):
            return float(mo.group(1)) if mo else None

        rows.append({
            KEY: f"{h.group(1)}/{h.group(2)}",
            "天气接口(ms)": fnum(weather),
            "AI访问(s)": fnum(ai),
            "总计(s)": fnum(total),
            "prompt": int(pt.group(1)) if pt else None,
            "completion": int(ct.group(1)) if ct else None,
            "total": int(tt.group(1)) if tt else None,
        })
    return rows


def disp_width(s):
    return sum(2 if ord(c) > 0x2E80 else 1 for c in str(s))


def pad(s, width, align="left"):
    s = str(s)
    gap = width - disp_width(s)
    if gap <= 0:
        return s
    return s + " " * gap if align == "left" else " " * gap + s


def fmt(v, col, as_float=False):
    if v is None:
        return "-"
    if (col in INT_COLS) and not as_float:
        return f"{int(v)}"
    return f"{v:.4f}"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def var(xs, ddof=1):
    xs = [x for x in xs if x is not None]
    if len(xs) <= ddof:
        return None
    mu = sum(xs) / len(xs)
    return sum((x - mu) ** 2 for x in xs) / (len(xs) - ddof)


def print_table(rows):
    headers = [KEY] + NUM_COLS
    data_strs = [[fmt(r[c], c) for c in NUM_COLS] for r in rows]

    stats = {}
    for c in NUM_COLS:
        vals = [r[c] for r in rows]
        v = var(vals)
        stats[c] = {"m": mean(vals), "s": (v ** 0.5 if v is not None else None), "v": v}
    stat_names = ["均值(Mean)", "标准差(Std)", "方差(Var)"]
    stat_strs = {c: [fmt(stats[c]["m"], c, True), fmt(stats[c]["s"], c, True), fmt(stats[c]["v"], c, True)]
                 for c in NUM_COLS}

    colw = [disp_width(h) for h in headers]
    for r, ds in zip(rows, data_strs):
        colw[0] = max(colw[0], disp_width(r[KEY]))
        for j in range(len(NUM_COLS)):
            colw[j + 1] = max(colw[j + 1], disp_width(ds[j]))
    for sn in stat_names:
        colw[0] = max(colw[0], disp_width(sn))
    for c in NUM_COLS:
        for sv in stat_strs[c]:
            colw[NUM_COLS.index(c) + 1] = max(colw[NUM_COLS.index(c) + 1], disp_width(sv))

    def line(l, m, r, fill="─"):
        return l + m.join(fill * (w + 2) for w in colw) + r

    print(line("┌", "┬", "┐"))
    print("│ " + " │ ".join(pad(h, colw[i], "left" if i == 0 else "right") for i, h in enumerate(headers)) + " │")
    print(line("├", "┼", "┤"))
    for r, ds in zip(rows, data_strs):
        cells = [pad(r[KEY], colw[0])] + [pad(ds[j], colw[j + 1], "right") for j in range(len(NUM_COLS))]
        print("│ " + " │ ".join(cells) + " │")
    print(line("├", "┼", "┤", "═"))
    print(f"▼ 总体统计 (n={len(rows)})")
    for i, sn in enumerate(stat_names):
        cells = [pad(sn, colw[0])] + [pad(stat_strs[c][i], colw[NUM_COLS.index(c) + 1], "right") for c in NUM_COLS]
        print("│ " + " │ ".join(cells) + " │")
    print(line("└", "┴", "┘"))


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else INPUT_FILE
    if not os.path.exists(path):
        alt = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.path.basename(path))
        path = alt if os.path.exists(alt) else path
    if not os.path.exists(path):
        print(f"[错误] 找不到输入文件: {path}")
        sys.exit(1)
    rows = extract(path)
    if not rows:
        print(f"[错误] 未从 {path} 解析到任何数据块。")
        sys.exit(1)
    print(f"输入文件: {os.path.abspath(path)}")
    print_table(rows)
