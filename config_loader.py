#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一读取应用配置的适配层。

配置来源按优先级从高到低：
1. 环境变量（适合命令行运行、自动化测试和临时覆盖）；
2. 项目根目录的 ``.streamlit/secrets.toml``（本地运行）；
3. Streamlit Secrets（Streamlit Community Cloud 等托管环境）。

必填项：
    AMAP_API_KEY, LLM_BASE_URL, LLM_API_KEY, LLM_MODEL

可选项：
    LLM_USE_JSON_MODE（默认 True）, LLM_TEMPERATURE,
    LLM_TOP_P, LLM_TOP_K, LLM_SEED

本模块不会打印、记录或返回密钥日志；缺项时只报告配置项名称。
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any, Mapping


PROJECT_ROOT = Path(__file__).resolve().parent
LOCAL_SECRETS_PATH = PROJECT_ROOT / ".streamlit" / "secrets.toml"

REQUIRED_SETTINGS = (
    "AMAP_API_KEY",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
)

OPTIONAL_DEFAULTS: dict[str, Any] = {
    "LLM_USE_JSON_MODE": True,
    "LLM_TEMPERATURE": None,
    "LLM_TOP_P": None,
    "LLM_TOP_K": None,
    "LLM_SEED": None,
}

SUPPORTED_SETTINGS = REQUIRED_SETTINGS + tuple(OPTIONAL_DEFAULTS)

_TYPED_OPTIONAL: dict[str, type] = {
    "LLM_USE_JSON_MODE": bool,
    "LLM_TEMPERATURE": float,
    "LLM_TOP_P": float,
    "LLM_TOP_K": int,
    "LLM_SEED": int,
}

_MISSING = object()
_CONFIG_HINT = (
    "请在本地的 .streamlit/secrets.toml、Streamlit Cloud 的 Secrets，"
    "或同名环境变量中配置后重试。"
)


class ConfigError(RuntimeError):
    """配置缺失或配置值格式不正确。错误消息中不包含配置值。"""


def _read_local_secrets() -> Mapping[str, Any]:
    if not LOCAL_SECRETS_PATH.is_file():
        return {}
    try:
        with LOCAL_SECRETS_PATH.open("rb") as secrets_file:
            data = tomllib.load(secrets_file)
    except OSError as exc:
        raise ConfigError(f"无法读取本地密钥文件：{LOCAL_SECRETS_PATH}（{exc}）") from None
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(
            f"本地密钥文件不是有效的 TOML：{LOCAL_SECRETS_PATH}，请检查格式。"
        ) from None
    return data if isinstance(data, dict) else {}


def _read_streamlit_secrets() -> Mapping[str, Any]:
    """只在托管环境的本地文件不存在时，尝试读取 Streamlit 注入的 Secrets。"""
    try:
        import streamlit as st

        secrets = st.secrets
        return {key: secrets[key] for key in SUPPORTED_SETTINGS if key in secrets}
    except Exception:
        # 未安装 Streamlit、未在 Streamlit 中运行或云端尚未配置 Secrets 时，
        # 都由后续的统一缺项提示处理，不泄露底层可能包含敏感值的异常内容。
        return {}


def _lookup_raw(name: str) -> Any:
    environment_value = os.environ.get(name)
    if environment_value is not None and environment_value != "":
        return environment_value

    if LOCAL_SECRETS_PATH.is_file():
        local_value = _read_local_secrets().get(name, _MISSING)
        return local_value

    return _read_streamlit_secrets().get(name, _MISSING)


def _coerce(name: str, value: Any) -> Any:
    if name in REQUIRED_SETTINGS:
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"配置项 {name} 必须是非空字符串。{_CONFIG_HINT}")
        return value.strip()

    expected_type = _TYPED_OPTIONAL[name]
    if expected_type is bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "on"}:
                return True
            if normalized in {"false", "0", "no", "off"}:
                return False
        raise ConfigError(f"配置项 {name} 必须是 true 或 false。")

    if expected_type is int:
        if isinstance(value, bool):
            raise ConfigError(f"配置项 {name} 必须是整数。")
        try:
            return int(value.strip()) if isinstance(value, str) else int(value)
        except (TypeError, ValueError, OverflowError):
            raise ConfigError(f"配置项 {name} 必须是整数。") from None

    if expected_type is float:
        if isinstance(value, bool):
            raise ConfigError(f"配置项 {name} 必须是数字。")
        try:
            return float(value.strip()) if isinstance(value, str) else float(value)
        except (TypeError, ValueError, OverflowError):
            raise ConfigError(f"配置项 {name} 必须是数字。") from None

    return value


def get_setting(name: str) -> Any:
    """读取一个已支持的配置项；缺失必填项时抛出 ConfigError。"""
    if name not in SUPPORTED_SETTINGS:
        raise KeyError(f"不支持的配置项：{name}")

    value = _lookup_raw(name)
    if value is _MISSING or value is None:
        if name in REQUIRED_SETTINGS:
            raise ConfigError(f"缺少必填配置项：{name}。{_CONFIG_HINT}")
        return OPTIONAL_DEFAULTS[name]
    return _coerce(name, value)


def get_settings() -> dict[str, Any]:
    """一次性读取全部已支持的配置项。"""
    return {name: get_setting(name) for name in SUPPORTED_SETTINGS}


def validate_required_settings() -> None:
    """在调用外部服务前检查必填项是否齐全。"""
    for name in REQUIRED_SETTINGS:
        get_setting(name)


def __getattr__(name: str) -> Any:
    """让 agent.py 可以继续用 config.LLM_MODEL 这样的写法读取配置。"""
    if name not in SUPPORTED_SETTINGS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return get_setting(name)
