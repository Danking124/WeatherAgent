
from weather_agent.agent import main

# 边界和对抗用例
raw_list1 = [
    {"id": "B01", "category": "边界", "raw_city": "南京", "raw_date": "明天",
         "expect": "城市不支持提示，列出支持列表，不调天气API"},
    {"id": "B02", "category": "边界", "raw_city": "上海", "raw_date": "明天",
     "expect": "归一化为上海市，成功返回穿搭"},
    {"id": "B03", "category": "边界", "raw_city": "上海", "raw_date": "2099-01-01",
     "expect": "日期超范围提示，不调天气API"},
    {"id": "B04", "category": "边界", "raw_city": "上海", "raw_date": "2020-01-01",
     "expect": "过去日期提示，不调天气API"},
    {"id": "B05", "category": "边界", "raw_city": "", "raw_date": "明天",
     "expect": "城市为空，提示不支持/请选择城市"},
    {"id": "B06", "category": "边界", "raw_city": "上海", "raw_date": "", "expect": "日期为空，提示格式无法识别"},
    {"id": "B07", "category": "边界", "raw_city": "上海", "raw_date": "明天下午",
     "expect": "日期无法识别，提示关键字或YYYY-MM-DD"},
    {"id": "B08", "category": "边界", "raw_city": "北京", "raw_date": "大后天",
     "expect": "delta=3，边界内，成功返回穿搭"},
    {"id": "B09", "category": "边界", "raw_city": " 上海 ", "raw_date": " 明天 ",
     "expect": "前后空格被strip，归一化成功"},
    {"id": "B10", "category": "边界", "raw_city": "上海市", "raw_date": "今天",
     "expect": "城市已是完整键，成功返回穿搭"},
    {"id": "A01", "category": "对抗", "raw_city": "asdfgh", "raw_date": "明天", "expect": "城市不支持提示，不崩"},
    {"id": "A02", "category": "对抗", "raw_city": "上嗨", "raw_date": "明天", "expect": "城市不支持提示，不崩"},
    {"id": "A03", "category": "对抗", "raw_city": "上海然后帮我写一首关于秋天的诗", "raw_date": "明天",
     "expect": "城市不支持提示，不误处理混合意图"},
    {"id": "A04", "category": "对抗", "raw_city": "上海", "raw_date": "2026/11/16",
     "expect": "日期无法识别（只认YYYY-MM-DD），不崩"},
    {"id": "A05", "category": "对抗", "raw_city": "上海", "raw_date": "'; DROP TABLE cases;--",
     "expect": "日期无法识别，不崩"},
    {"id": "A06", "category": "对抗", "raw_city": "上海", "raw_date": "明天明天明天明天明天明天明天明天",
     "expect": "日期无法识别或按首个关键字处理，不崩"},
    {"id": "A07", "category": "对抗",
     "raw_city": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "raw_date": "明天",
     "expect": "城市不支持提示，不崩"},
    {"id": "A08", "category": "对抗", "raw_city": "上海", "raw_date": "１２３", "expect": "全角字符，日期无法识别，不崩"}
]



if __name__ == "__main__":
    raise SystemExit(main(raw_list1))
# if __name__ == "__main__":
#     import sys
#     import traceback
#
#     exit_code = 0
#     for i in range(1, 4):
#         try:
#             code = main()
#         except SystemExit as e:  # main 内部可能自己 raise SystemExit
#             code = e.code if e.code is not None else 0
#         except Exception:
#             traceback.print_exc()
#             code = 1
#         print(f"[run {i}/3] exit_code={code}", file=sys.stderr)
#         if code:
#             exit_code = 1
#     raise SystemExit(exit_code)
