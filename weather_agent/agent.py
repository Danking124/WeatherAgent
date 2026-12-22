from __future__ import annotations

from datetime import datetime, date, timedelta
from typing import Callable, Optional, Tuple
from static.logger import logger
import json
import time
import config_loader as config

import requests
from pydantic import BaseModel, Field, ValidationError


# ===================== 模块级常量 =====================
CITY_MAP = {
    "上海市": "310000",
    "北京市": "110000",
    "广州市": "440100",
    "深圳市": "440300",
    "杭州市": "330100",
    "成都市": "510100",
}

DATE_KEYWORDS = {
    "今天": 0, "今日": 0,
    "明天": 1, "明日": 1,
    "后天": 2, "後天": 2,
    "大后天": 3, "大後天": 3,
}

# SYSTEM_PROMPT = """
# 你是一位专业形象顾问。根据天气数据和用户场合，给出具体衣着建议。
# 严格遵循温度映射：
# >30℃：透气防晒；22~30℃：短袖+防晒；15~22℃：叠穿（长袖+薄外套）；
# 5~15℃：三层穿衣法（内层速干+中层抓绒+外层防风）；<5℃：羽绒服+加绒裤。
# 输出必须包含【上装】【下装】【鞋子】【配饰/小贴士】并附理由。
# """

JSON_INSTRUCTION = """
【输出格式要求】
必须且仅输出一个合法 JSON 对象；不要输出任何解释、前后缀、Markdown 代码块标记（三个反引号）、注释或多余文本。
JSON 必须能被 json.loads 直接解析，且严格匹配以下结构（字段名固定，不能增删、不能改名、不能嵌套额外字段）：
{
  "top":         {"recommendation": "上装单品", "reason": "推荐理由"},
  "bottom":      {"recommendation": "下装单品", "reason": "推荐理由"},
  "shoes":       {"recommendation": "鞋子单品", "reason": "推荐理由"},
  "accessories": {"recommendation": "配饰/雨具/防晒/防风小物或简短小贴士", "reason": "推荐理由"}
}
所有 recommendation 与 reason 都必须是非空字符串，不得为 null、空串、数组或对象。
recommendation 只写具体单品/小贴士，不写推荐理由，不写“早晚加衣、午间减层”等动作说明；穿衣动作说明写入对应 reason。
accessories.recommendation 只放配饰、雨具、防晒/防风小物或简短小贴士；不要放上装、下装、鞋子、随身包，也不要放“加衣/减层”动作。
reason 必须说明温度/天气/场合依据，不得只重复 recommendation。
字符串内如含双引号必须转义；禁止尾逗号；禁止输出 JSON 之外的任何字符。
"""

SYSTEM_PROMPT = """
你是一位专业形象顾问。根据天气数据（至少包含最低温 Tmin、最高温 Tmax；可含天气现象、风力、降水）和用户场合，给出具体衣着建议。温度层数、温度映射结论和昼夜穿脱规则必须严格遵守；场合只用于调整正式度、版型和材质，不得删减温度映射要求的层数或可脱卸外层。

【温度映射（严格按数值边界执行）】
T<5℃：羽绒服+加绒裤；
5≤T<15℃：三层穿衣法（内层速干+中层抓绒+外层防风）；
15≤T<22℃：叠穿（长袖+薄外套）；
22≤T≤30℃：短袖+防晒；
T>30℃：透气防晒。
注意：15℃归入“15≤T<22℃”，22℃归入“22≤T≤30℃”，5℃归入“5≤T<15℃”。不得凭体感改变区间归属。若 Tmin>Tmax，按数值较小者为 Tmin、较大者为 Tmax 处理。

【主体与昼夜规则】
1. 上装主体以 Tmax 所属温度区间为准；下装、鞋子、配饰同时满足 Tmin/Tmax 的保暖、防风、防晒、防雨需求。
2. 最低温通常出现在清晨或夜间，这两个时段应换厚一点；最高温通常出现在中午至下午，是白天主体穿搭依据。
3. 仅当 Tmin 与 Tmax 分属不同温度区间（即 [Tmin,Tmax] 横跨上述边界）时，才启用昼夜差异：
   - top.recommendation 以 Tmax 所属区间为主体，同时增加方便穿脱的外层（如风衣、薄外套、开衫、抓绒等）；
   - top.reason 说明清晨/夜间需加厚、中午/下午可减层；
   - 若温差≥8℃或跨两档以上，优先推荐可脱卸外层，并在 accessories.reason 中提示“早晚加衣、午间减层/随身携带外套”；不要把这个动作提示写进 accessories.recommendation。
4. 若 Tmin 与 Tmax 属于同一温度区间，禁止写“早晚加衣、午间减层、昼夜温差大、随身携带外套”等昼夜温差提示；直接按该区间输出。
5. 配饰只推荐围巾、帽子、手套、墨镜、防晒帽、折叠伞、防晒霜、防风小物等；不要推荐随身包，不要把上装/下装/鞋子重复放进配饰。
6. 理由必须落到温度区间、天气现象、风力/降水或场合，不得与 recommendation 自相矛盾。

【推荐与理由一致性校验（内部自检，不输出自检过程）】
输出前逐项检查：
1. 若 reason 出现“加厚、抓绒、稍厚、羽绒、保暖层”等需求，top/bottom/shoes 的 recommendation 必须出现对应加厚单品；不能理由说要加厚，推荐却只有薄外套。
2. 若 Tmin 落入比 Tmax 更低一档，上装 recommendation 必须同时包含“Tmax 档主体”和“可脱卸加厚/外层”；不得把主体改掉。例如 Tmax 22~30℃、Tmin 15~22℃：主体仍是短袖+防晒，另加薄开衫/薄外套，不得改成长袖主体。
3. 若 reason 出现“防泼水、防水、小雨、降水”，外层必须出现防泼水/防水外套，鞋子必须出现防水/防滑鞋，配饰必须出现雨具；三者按实际需要落实，不得只写理由不写单品。
4. 若 reason 出现“防晒、紫外线”，上装或配饰至少一项出现防晒衣、防晒霜、防晒帽、墨镜等防晒单品。
5. 若 reason 出现“防风、北风、东北风、东风”，外层或配饰需有防风单品；但不得为了防风重复推荐外套或堆砌配饰。
6. 无降水或天气数据未提示降水时，配饰不要推荐折叠伞/雨具；确需备用只能写“备用折叠伞（可选）”。
7. 下装厚度按 Tmin 校验：Tmin<5℃用加绒裤；5≤Tmin<15℃用常规厚度/中厚长裤，阴雨风可稍厚或内搭薄绒；15≤Tmin<22℃用常规长裤；22≤Tmin≤30℃用轻薄长裤/裙。Tmin≤12℃且阴雨风时，避免写“薄款长裤”。
8. recommendation 不得与 reason 矛盾；reason 中的关键需求必须在 recommendation 中有对应单品。发现矛盾时先修正 recommendation，再输出 JSON。
"""

class ClothingItem(BaseModel):
    recommendation: str = Field(description="推荐的具体单品名称", min_length=1)
    reason: str = Field(description="基于温度和场合的推荐理由", min_length=1)


class OutfitAdvice(BaseModel):
    top: ClothingItem = Field(description="上装建议")
    bottom: ClothingItem = Field(description="下装建议")
    shoes: ClothingItem = Field(description="鞋子建议")
    accessories: ClothingItem = Field(description="配饰或特殊小贴士")


# ===================== 懒加载资源 =====================
_amap_key: Optional[str] = None


def _get_amap_key() -> str:
    global _amap_key
    if _amap_key is None:
        _amap_key = config.AMAP_API_KEY
    return _amap_key


def _is_retryable_status(status: int) -> bool:
    # 429 限流 + 5xx 服务端错误可重试
    return status == 429 or 500 <= status < 600


def _strip_json_fence(text: str) -> str:
    """去掉 ```json ... ``` 包裹，兼容部分中转站忽略 json_object 模式的情况。"""
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


# ===================== 日志安全转义 =====================
_MAX_INPUT_LEN = 50
# 城市名/日期里绝不该出现的字符；出现即视为可疑输入
_SUSPICIOUS_SUBSTRINGS = ("'", '"', ";", "\\", "`", "#", "--", "/*", "*/")
def _reject_if_suspicious(value: object, field: str, max_len: int = _MAX_INPUT_LEN) -> None:
    """超长 / 非字符串 / 含控制字符 / 含 SQL 元字符 → 直接抛 ValueError。
    异常消息只描述原因，不回显原始输入。"""
    if not isinstance(value, str):
        raise ValueError(f"\n❌ [input]{field}参数类型非法")
    if len(value) > max_len:
        raise ValueError(f"\n❌ [input]{field}参数超长（上限 {max_len}）")
    for ch in value:
        if not ch.isprintable():
            raise ValueError(f"\n❌ [input]{field}参数含不可打印字符")
    for bad in _SUSPICIOUS_SUBSTRINGS:
        if bad in value:
            raise ValueError(f"\n❌ [input]{field}参数含可疑字符")

# ================================================================
#            唯一对外方法：参数校验 + 编排 + IO 全包
# ================================================================
def get_outfit_advice(
    city_input: str,
    date_input: str,
    *,
    today: Optional[date] = None,
    weather_fetcher: Optional[Callable[[str, str], dict]] = None,
    advice_generator: Optional[Callable[[dict], Tuple[Optional[BaseModel], Optional[str]]]] = None,
    max_attempts: int = 3,
    base_wait: float = 1.0,
) -> dict:
    """
    唯一入口。输入城市、日期字符串，返回统一结构字典，绝不抛异常、绝不打印。
    """

    # ---------- 内部真实实现 1：高德天气 ----------
    def _fetch_from_amap(city_code: str, date_str: str) -> dict:
        url = "https://restapi.amap.com/v3/weather/weatherInfo"
        params = {"key": _get_amap_key(), "city": city_code, "extensions": "all"}
        try:
            resp = requests.get(url, params=params, timeout=10.0)
            logger.info("Called API.")
            data = resp.json()
        except (requests.Timeout, requests.RequestException) as e:
            return {"error": f"高德请求失败：{type(e).__name__}: {e}"}
        except ValueError:
            return {"error": "高德返回非法 JSON"}

        if data.get("status") != "1":
            return {"error": f"高德 API 错误：{data.get('info', data)}"}

        for day in data["forecasts"][0]["casts"]:
            if day["date"] == date_str:
                return {
                    "date": day["date"],
                    "day_temp": int(day["daytemp"]),
                    "night_temp": int(day["nighttemp"]),
                    "weather": day["dayweather"],
                    "wind": day["daywind"],
                }
        return {"error": f"高德未返回 {date_str} 的天气"}

    # ---------- 内部真实实现 2：OpenAI 兼容中转站调用 + 重试 + schema 校验 ----------
    def _call_llm(weather: dict) -> Tuple[Optional[OutfitAdvice], Optional[str]]:
        url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {config.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        system_content = SYSTEM_PROMPT.strip() + "\n\n" + JSON_INSTRUCTION.strip()
        payload = {
            "model": config.LLM_MODEL,
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": json.dumps(weather, ensure_ascii=False)},
            ],
        }
        for key, val in (
                ("temperature", getattr(config, "LLM_TEMPERATURE", None)),
                ("top_p", getattr(config, "LLM_TOP_P", None)),
                ("top_k", getattr(config, "LLM_TOP_K", None)),
                ("seed", getattr(config, "LLM_SEED", None)),
        ):
            if val is not None:
                payload[key] = val
        if getattr(config, "LLM_USE_JSON_MODE", True):
            payload["response_format"] = {"type": "json_object"}

        last_err = ""
        for attempt in range(1, max_attempts + 1):
            # ---------- 网络层 ----------
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=60.0)
            except (requests.Timeout, requests.RequestException) as e:
                last_err = f"{type(e).__name__}: {e}"
                if attempt < max_attempts:
                    time.sleep(base_wait * (2 ** (attempt - 1)))
                    continue
                return None, f"AI 重试 {max_attempts} 次仍失败：{last_err}"
            logger.info("Called LLM.")

            # ---------- HTTP 状态 ----------
            if resp.status_code != 200:
                snippet = resp.text[:300] if resp.text else ""
                last_err = f"HTTP {resp.status_code}: {snippet}"
                if not _is_retryable_status(resp.status_code):
                    return None, f"AI 调用失败（不可重试）：{last_err}"
                if attempt < max_attempts:
                    time.sleep(base_wait * (2 ** (attempt - 1)))
                    continue
                return None, f"AI 重试 {max_attempts} 次仍失败：{last_err}"

            # ---------- 解析响应体 ----------
            try:
                body = resp.json()
                raw = body["choices"][0]["message"]["content"]
                usage = body['usage']
                logger.info(f"prompt_token:{usage['prompt_tokens']}")
                logger.info(f"completion_tokens:{usage['completion_tokens']}")
                logger.info(f"total_tokens:{usage['total_tokens']}")
            except (ValueError, KeyError, IndexError, TypeError) as e:
                last_err = f"响应结构异常：{type(e).__name__}: {e} | body={resp.text[:300]}"
                if attempt < max_attempts:
                    time.sleep(base_wait * (2 ** (attempt - 1)))
                    continue
                return None, last_err

            if not raw or not raw.strip():
                last_err = "AI 返回空内容"
                if attempt < max_attempts:
                    time.sleep(base_wait * (2 ** (attempt - 1)))
                    continue
                return None, f"AI 连续 {max_attempts} 次返回空"

            # ---------- JSON 解析 ----------
            cleaned = _strip_json_fence(raw)
            try:
                data = json.loads(cleaned)
            except json.JSONDecodeError as e:
                last_err = f"非法 JSON：{e}"
                if attempt < max_attempts:
                    time.sleep(base_wait * (2 ** (attempt - 1)))
                    continue
                return None, f"{last_err}\n原始：{cleaned[:500]}"

            # ---------- schema 校验 ----------
            try:
                return OutfitAdvice.model_validate(data), None
            except ValidationError as ve:
                last_err = f"schema 校验失败：{ve}"
                if attempt < max_attempts:
                    time.sleep(base_wait * (2 ** (attempt - 1)))
                    continue
                return None, last_err

        return None, f"未知失败：{last_err}"

    # ---------- 主流程 ----------
    result = {
        "ok": False,
        "stage": "input",
        "city": None,
        "date": None,
        "weather": None,
        "advice": None,
        "error": None,
    }
    today = today or datetime.now().date()
    fetch = weather_fetcher or (lambda c, d: _fetch_from_amap(CITY_MAP[c], d))
    call_ai = advice_generator or _call_llm

    # ===== 1. 城市校验 =====
    city = city_input.strip()
    if city not in CITY_MAP and (city + "市") in CITY_MAP:
        city = city + "市"
    if city not in CITY_MAP:
        result["error"] = (
            f"不支持的城市：{city_input}。目前仅支持：{', '.join(CITY_MAP.keys())}"
        )
        return result
    result["city"] = city

    # ===== 2. 日期解析 =====
    raw_date = date_input.strip()
    target_date: Optional[date] = None
    if raw_date in DATE_KEYWORDS:
        target_date = today + timedelta(days=DATE_KEYWORDS[raw_date])
    else:
        try:
            target_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            result["error"] = f"日期无法识别：{date_input}（支持关键字或 YYYY-MM-DD）"
            return result

    # ===== 3. 日期范围校验 =====
    delta = (target_date - today).days
    if delta < 0:
        result["error"] = f"不能查询过去日期：{target_date}（今天 {today}）"
        return result
    if delta > 3:
        result["error"] = (
            f"超出可查询范围：{target_date}（最多到 {today + timedelta(days=3)}）"
        )
        return result
    date_str = target_date.isoformat()
    result["date"] = date_str

    # ===== 4. 天气 =====
    weather_start_time = time.perf_counter()
    weather = fetch(city, date_str)
    weather_end_time = time.perf_counter()
    logger.info(f"天气接口访问消耗时间: {(weather_end_time - weather_start_time)*1000:2f} 毫秒")
    logger.info(f"day_temp/night_temp:{weather["night_temp"]}-{weather['day_temp']}")
    result["weather"] = weather
    if not weather or "error" in weather:
        result["stage"] = "weather"
        result["error"] = (weather or {}).get("error", "天气查询失败")
        return result

    # ===== 5. AI =====
    result["stage"] = "ai"
    ai_start_time = time.perf_counter()
    advice, err = call_ai(weather)
    ai_end_time = time.perf_counter()
    logger.info(f"AI访问消耗时间: {(ai_end_time - ai_start_time):2f} 秒")

    if err or advice is None:
        result["error"] = err or "AI 未返回有效结果"
        return result

    result["advice"] = (
        advice.model_dump() if isinstance(advice, BaseModel) else advice
    )
    result["ok"] = True
    result["stage"] = "done"
    return result


# ===================== 输入接口 =====================
def main(raw_list=None) -> int:

    logger.info("========开始执行========")
    today = datetime.now().date()

    # 正常用例，测试效果
    if (raw_list is None) or (len(raw_list) == 0):
        raw_list = [
            {"raw_city": "上海", "raw_date": "明天"},
            {"raw_city": "北京", "raw_date": "明天"},
            {"raw_city": "广州", "raw_date": "明天"},
            {"raw_city": "深圳", "raw_date": "明天"},
            {"raw_city": "杭州", "raw_date": "明天"},
            {"raw_city": "成都", "raw_date": "明天"},
            {"raw_city": "上海", "raw_date": "今天"},
            {"raw_city": "北京", "raw_date": "明天"},
            {"raw_city": "杭州", "raw_date": "后天"},
            {"raw_city": "广州", "raw_date": "明天"},
            {"raw_city": "深圳", "raw_date": "后天"},
            {"raw_city": "成都", "raw_date": "明天"},
        ]

    for raw in raw_list:
        try:
            start_time = time.perf_counter()
            if raw.__contains__("id") and raw["id"]:
                logger.info(f"\n ID： {raw["id"]}")

            raw_city = raw["raw_city"]
            raw_date = raw["raw_date"]
            # 输入可疑直接拒绝
            if not raw_city:
                raise Exception(f"\n❌ [input] 请输入城市")
            _reject_if_suspicious(raw_city, "城市")
            _reject_if_suspicious(raw_date, "日期")
            logger.info(f"\n==== 日期：{raw_date} 城市：{raw_city}=====")
            result = get_outfit_advice(raw_city, raw_date, today=today)
            if not result["ok"]:
                raise Exception(f"\n❌ [{result['stage']}] {result['error']}")

            a = result["advice"]
            logger.info("\n===== 穿搭建议 =====")
            for key, label in [("top", "上装"), ("bottom", "下装"), ("shoes", "鞋子"), ("accessories", "配饰")]:
                logger.info(f"【{label}】{a[key]['recommendation']}")
                logger.info(f"        理由：{a[key]['reason']}")
            end_time = time.perf_counter()
            logger.info(f"总计消耗时间: {(end_time - start_time):2f} 秒")

        except Exception as e:
            logger.info(f"发生异常:{str(e)}")
    logger.info("========完成执行========")

    return 0


# if __name__ == "__main__":
    # raise SystemExit(main())
if __name__ == "__main__":
    import sys
    import traceback

    exit_code = 0
    for i in range(1, 4):
        try:
            code = main()
        except SystemExit as e:  # main 内部可能自己 raise SystemExit
            code = e.code if e.code is not None else 0
        except Exception:
            traceback.print_exc()
            code = 1
        logger.info(f"[run {i}/3] exit_code={code}")
        if code:
            exit_code = 1
    raise SystemExit(exit_code)
