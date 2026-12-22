#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""晴日穿搭网页的轻量后端。

只使用 Python 标准库提供页面和接口，穿搭查询仍交给 main.get_outfit_advice。
启动方式：
    python 判定明后天传什么/web_server.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from datetime import datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


CORE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CORE_DIR.parent
STATIC_DIR = PROJECT_ROOT / "static"
WEB_DIR = PROJECT_ROOT / "web"
RESULT_DIR = CORE_DIR / "result"

for module_dir in (STATIC_DIR, CORE_DIR):
    module_path = str(module_dir)
    if module_path not in sys.path:
        sys.path.insert(0, module_path)

# logger 使用相对路径写 app.log；固定到 result 目录，避免从不同目录启动时日志乱跑。
RESULT_DIR.mkdir(parents=True, exist_ok=True)
os.chdir(RESULT_DIR)

from main import CITY_MAP, get_outfit_advice  # noqa: E402


MAX_BODY_BYTES = 8 * 1024
MAX_INPUT_LENGTH = 50
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
QUICK_DATES = (("今天", 0), ("明天", 1), ("后天", 2), ("大后天", 3))
WEEKDAY_NAMES = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; connect-src 'self'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
}


def _error_payload(message: str, stage: str = "input") -> dict:
    """与 get_outfit_advice 的返回结构保持一致，前端可以统一处理。"""
    return {
        "ok": False,
        "stage": stage,
        "city": None,
        "date": None,
        "weather": None,
        "advice": None,
        "error": message,
    }


class OutfitRequestHandler(BaseHTTPRequestHandler):
    server_version = "OutfitWeb/1.0"

    def _write_response(
        self,
        status: int,
        body: bytes,
        content_type: str,
        cache_control: str = "no-store",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # 浏览器在请求途中关闭连接时不需要打印长串异常。
            pass

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._write_response(status, body, "application/json; charset=utf-8")

    def _send_text(self, status: int, message: str) -> None:
        body = message.encode("utf-8")
        self._write_response(status, body, "text/plain; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler 约定的方法名
        path = urlsplit(self.path).path

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "service": "weather-outfit-web"})
            return
        if path == "/api/options":
            self._handle_options()
            return

        asset = ASSETS.get(path)
        if asset is None:
            if path.startswith("/api/"):
                self._send_json(HTTPStatus.NOT_FOUND, _error_payload("接口不存在"))
            else:
                self._send_text(HTTPStatus.NOT_FOUND, "页面不存在")
            return

        filename, content_type = asset
        try:
            body = (WEB_DIR / filename).read_bytes()
        except OSError:
            self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, "页面资源暂时无法读取")
            return

        cache_control = "no-cache" if filename == "index.html" else "public, max-age=300"
        self._write_response(HTTPStatus.OK, body, content_type, cache_control)

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler 约定的方法名
        path = urlsplit(self.path).path
        if path != "/api/advice":
            self._send_json(HTTPStatus.NOT_FOUND, _error_payload("接口不存在"))
            return

        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self._send_json(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                _error_payload("请求需要使用 application/json 格式"),
            )
            return

        length_header = self.headers.get("Content-Length")
        try:
            content_length = int(length_header)
        except (TypeError, ValueError):
            self._send_json(
                HTTPStatus.LENGTH_REQUIRED,
                _error_payload("请求缺少有效的 Content-Length"),
            )
            return

        if content_length <= 0:
            self._send_json(HTTPStatus.BAD_REQUEST, _error_payload("请求内容不能为空"))
            return
        if content_length > MAX_BODY_BYTES:
            self.close_connection = True
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, _error_payload("请求内容过大"))
            return

        raw_body = self.rfile.read(content_length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, _error_payload("请求内容不是有效的 JSON"))
            return

        if not isinstance(payload, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, _error_payload("请求内容需要是一个 JSON 对象"))
            return

        city = payload.get("city")
        date_input = payload.get("date")
        if not isinstance(city, str) or not isinstance(date_input, str):
            self._send_json(HTTPStatus.BAD_REQUEST, _error_payload("city 和 date 都需要是字符串"))
            return

        city = city.strip()
        date_input = date_input.strip()
        if not city or not date_input:
            self._send_json(HTTPStatus.BAD_REQUEST, _error_payload("请填写城市和日期"))
            return
        if len(city) > MAX_INPUT_LENGTH or len(date_input) > MAX_INPUT_LENGTH:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                _error_payload(f"城市或日期过长（上限 {MAX_INPUT_LENGTH} 个字符）"),
            )
            return
        if any(not char.isprintable() for char in city + date_input):
            self._send_json(HTTPStatus.BAD_REQUEST, _error_payload("城市或日期含有不可打印字符"))
            return

        try:
            result = get_outfit_advice(city, date_input)
        except Exception:  # 页面接口兜底：核心模块出现意外时仍返回可读的 JSON。
            traceback.print_exc()
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                _error_payload("服务暂时开小差了，请稍后再试一次。", stage="server"),
            )
            return

        if not isinstance(result, dict):
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                _error_payload("服务返回了无法识别的结果，请稍后再试一次。", stage="server"),
            )
            return

        self._send_json(HTTPStatus.OK, result)

    def _handle_options(self) -> None:
        today = datetime.now().date()
        dates = []
        for keyword, offset in QUICK_DATES:
            target = today + timedelta(days=offset)
            dates.append(
                {
                    "value": keyword,
                    "label": keyword,
                    "date": target.isoformat(),
                    "weekday": WEEKDAY_NAMES[target.weekday()],
                }
            )

        cities = [
            {
                "value": city_name,
                "label": city_name[:-1] if city_name.endswith("市") else city_name,
            }
            for city_name in CITY_MAP
        ]
        self._send_json(
            HTTPStatus.OK,
            {"today": today.isoformat(), "cities": cities, "dates": dates},
        )


def _port_number(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("端口需要是整数") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("端口需要在 1～65535 之间")
    return port


def main() -> int:
    parser = argparse.ArgumentParser(description="启动晴日穿搭网页")
    parser.add_argument(
        "--host",
        default=os.environ.get("WEATHER_WEB_HOST", DEFAULT_HOST),
        help=f"监听地址（默认 {DEFAULT_HOST}，仅本机可访问）",
    )
    parser.add_argument(
        "--port",
        type=_port_number,
        default=os.environ.get("WEATHER_WEB_PORT", str(DEFAULT_PORT)),
        help=f"监听端口（默认 {DEFAULT_PORT}）",
    )
    args = parser.parse_args()

    try:
        server = ThreadingHTTPServer((args.host, args.port), OutfitRequestHandler)
    except OSError as exc:
        print(f"启动失败：{exc}", file=sys.stderr)
        return 1

    actual_port = server.server_address[1]
    display_host = "127.0.0.1" if args.host in ("0.0.0.0", "::") else args.host
    print(f"晴日穿搭页面已启动：http://{display_host}:{actual_port}")
    print("按 Ctrl+C 停止服务。", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
