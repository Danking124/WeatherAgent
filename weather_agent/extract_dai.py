
#!/usr/bin/env python3
"""
extract_dai.py - 从 DAI_Age.txt 提取每组3个耗时+3个token，
输出以"日期/城市"为第一列的全量明细表 + 底部总体统计（均值/标准差/方差）。
用法: python extract_dai.py <输入txt> <输出xlsx>
"""
import re, sys
import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

def extract(txt_path):
    """解析原始txt，返回 DataFrame"""
    with open(txt_path, 'r', encoding='utf-8') as f:
        content = f.read()

    blocks = re.split(r'=+\s*(.+?)\s*=+', content)
    # blocks: [pre_text, header1, body1, header2, body2, ...]
    rows = []
    for i in range(1, len(blocks)-1, 4):
        header = blocks[i]
        body = blocks[i+1]
        m = re.search(r'(今天|明天|后天).*?(上海|北京|广州|深圳|杭州|成都)', header)
        if not m:
            continue
        date_str, city = m.group(1), m.group(2)

        weather_ms = re.search(r'天气接口消耗时间[：:]\s*([\d.]+)', body)
        ai_sec = re.search(r'AI访问消耗时间[：:]\s*([\d.]+)', body)
        total_sec = re.search(r'总计消耗时间[：:]\s*([\d.]+)', body)
        prompt_tok = re.search(r'prompt_tokens?[：:]\s*(\d+)', body)
        comp_tok = re.search(r'completion_tokens?[：:]\s*(\d+)', body)
        total_tok = re.search(r'total_tokens?[：:]\s*(\d+)', body)

        rows.append({
            '日期/城市': f"{date_str}/{city}",
            '天气接口消耗时间(毫秒)': float(weather_ms.group(1)) if weather_ms else None,
            'AI访问消耗时间(秒)': float(ai_sec.group(1)) if ai_sec else None,
            '总计消耗时间(秒)': float(total_sec.group(1)) if total_sec else None,
            'prompt_token': int(prompt_tok.group(1)) if prompt_tok else None,
            'completion_tokens': int(comp_tok.group(1)) if comp_tok else None,
            'total_tokens': int(total_tok.group(1)) if total_tok else None,
        })
    return pd.DataFrame(rows)


def write_excel(df, output_path):
    """输出全量明细 + 底部总体统计"""
    num_cols = df.columns[1:].tolist()
    n = len(df)

    # 计算统计
    stats = {}
    for col in num_cols:
        stats[col] = {
            '均值(Mean)': df[col].mean(),
            '标准差(Std)': df[col].std(ddof=1),
            '方差(Var)': df[col].var(ddof=1)
        }

    wb = Workbook()
    ws = wb.active
    ws.title = "测试结果"

    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill("solid", fgColor="2F5496")
    data_fill = PatternFill("solid", fgColor="DCE6F1")
    stats_fill = PatternFill("solid", fgColor="FFF2CC")
    stats_font = Font(bold=True, size=10)
    thin_border = Border(
        left=Side('thin'), right=Side('thin'),
        top=Side('thin'), bottom=Side('thin')
    )

    headers = ['日期/城市'] + num_cols

    # 表头
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = thin_border

    # 数据行
    for row_idx, (_, r) in enumerate(df.iterrows(), 2):
        for col_idx, col_name in enumerate(headers, 1):
            val = r[col_name]
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = thin_border
            if col_idx == 1:
                cell.alignment = Alignment(horizontal='center')
            else:
                cell.alignment = Alignment(horizontal='right')
                if isinstance(val, float):
                    cell.number_format = '0.0000'
                elif isinstance(val, (int, np.integer)):
                    cell.number_format = '0'
            if row_idx % 2 == 0:
                cell.fill = data_fill

    # 分隔行
    sep_row = n + 2
    ws.cell(row=sep_row, column=1, value=f"▼ 总体统计（n={n}）")
    ws.cell(row=sep_row, column=1).font = Font(bold=True, size=10, color="2F5496")
    ws.merge_cells(start_row=sep_row, start_column=1, end_row=sep_row, end_column=len(headers))
    for c in range(1, len(headers)+1):
        ws.cell(row=sep_row, column=c).border = Border(top=Side('medium'), bottom=Side('thin'))

    # 统计行
    for i, stat_name in enumerate(['均值(Mean)', '标准差(Std)', '方差(Var)']):
        row_num = sep_row + 1 + i
        ws.cell(row=row_num, column=1, value=stat_name).font = stats_font
        ws.cell(row=row_num, column=1).fill = stats_fill
        ws.cell(row=row_num, column=1).border = thin_border
        ws.cell(row=row_num, column=1).alignment = Alignment(horizontal='center')
        for col_idx, col in enumerate(num_cols, 2):
            val = stats[col][stat_name]
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.font = stats_font
            cell.fill = stats_fill
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='right')  
            if isinstance(val, float):
                cell.number_format = '0.0000'

    # 列宽
    ws.column_dimensions['A'].width = 14
    for i in range(2, len(headers)+1):
        ws.column_dimensions[get_column_letter(i)].width = 20
    ws.freeze_panes = 'A2'

    wb.save(output_path)
    print(f"[OK] 已输出: {output_path} ({n} 行明细 + 3 行统计)")


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("用法: python extract_dai.py <输入.txt> <输出.xlsx>")
        sys.exit(1)
    df = extract(sys.argv[1])
    write_excel(df, sys.argv[2])