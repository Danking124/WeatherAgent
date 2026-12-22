#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""晴日穿搭：Streamlit 部署入口。

本地启动：
    streamlit run streamlit_app.py
"""
from __future__ import annotations

import html
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import streamlit as st

from config_loader import ConfigError, validate_required_settings
from static.logger import logger
from weather_agent.agent import CITY_MAP, get_outfit_advice


WEEKDAY_NAMES = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
QUICK_DATE_OFFSETS = (("今天", 0), ("明天", 1), ("后天", 2), ("大后天", 3))

ADVICE_ITEMS = (
    ("top", "上装", "👕", "top"),
    ("bottom", "下装", "👖", "bottom"),
    ("shoes", "鞋子", "👟", "shoes"),
    ("accessories", "配饰", "🧣", "accessories"),
)

STAGE_LABELS = {
    "input": "输入校验",
    "weather": "天气查询",
    "ai": "AI 建议生成",
    "server": "服务处理",
}

FAVICON_PATH = Path(__file__).resolve().parent / "static" / "favicon.svg"


CSS = """
<style>
:root {
  --wa-ink: #283548;
  --wa-muted: #697383;
  --wa-sun: #f4b247;
  --wa-sun-deep: #df962c;
  --wa-paper: #fffdf8;
  --wa-soft-paper: #fffaf1;
  --wa-line: rgba(107, 91, 67, .14);
}

.stApp {
  color: var(--wa-ink);
  font-family: "PingFang SC", "Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans SC", system-ui, sans-serif;
  background:
    radial-gradient(circle at 8% 2%, rgba(255, 221, 143, .55), transparent 29rem),
    radial-gradient(circle at 96% 10%, rgba(198, 229, 222, .68), transparent 28rem),
    linear-gradient(180deg, #fbf8f1 0%, #f8f4eb 55%, #f3eee4 100%);
  background-attachment: fixed;
}

[data-testid="stHeader"] {
  background: transparent;
}

/* 右上角只保留运行状态／loading；隐藏 Deploy 按钮和主菜单。 */
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"] {
  display: none !important;
}

.block-container {
  max-width: 1120px !important;
  padding: 1.35rem 1.5rem 1.4rem !important;
}

.stApp .stMarkdown {
  color: var(--wa-ink);
}

/* ---------- 头部 ---------- */
.wa-hero {
  position: relative;
  min-height: 294px;
  padding-top: 4px;
  margin-bottom: 14px;
}

.wa-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.wa-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--wa-ink);
  font-size: 20px;
  font-weight: 800;
  letter-spacing: .05em;
}

.wa-brand-icon {
  display: inline-grid;
  place-items: center;
  width: 38px;
  height: 38px;
  color: #c9851f;
  font-size: 29px;
  line-height: 1;
  background: #ffe5a6;
  border-radius: 13px;
  box-shadow: 0 6px 16px rgba(219, 155, 54, .2);
}

.wa-top-badge {
  padding: 6px 14px;
  color: #78715f;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: .04em;
  background: rgba(255, 255, 255, .58);
  border: 1px solid rgba(255, 255, 255, .9);
  border-radius: 999px;
  box-shadow: 0 4px 14px rgba(116, 98, 60, .05);
  backdrop-filter: blur(10px);
}

.wa-hero-copy {
  position: relative;
  z-index: 2;
  max-width: 680px;
  padding-top: 38px;
}

.wa-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 15px;
  padding: 6px 13px;
  color: #976018;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: .035em;
  background: rgba(255, 237, 200, .85);
  border: 1px solid rgba(240, 181, 76, .2);
  border-radius: 999px;
}

.wa-hero h1.wa-title {
  margin: 0;
  padding: 0;
  color: #273347;
  font-family: inherit;
  font-size: clamp(2.5rem, 5.15vw, 4.15rem);
  font-weight: 800;
  line-height: 1.17;
  letter-spacing: -.04em;
}

.wa-title .wa-accent {
  position: relative;
  display: inline-block;
  color: #e2992d;
}

.wa-title .wa-accent::after {
  position: absolute;
  right: 0;
  bottom: -.04em;
  left: 0;
  z-index: -1;
  height: .14em;
  content: "";
  background: linear-gradient(90deg, rgba(251, 213, 127, .72), rgba(248, 190, 89, .22));
  border-radius: 999px;
}

.wa-lead {
  max-width: 550px;
  margin: 20px 0 0;
  color: #626d7c;
  font-size: 16px;
  line-height: 1.9;
}

.wa-hero-art {
  position: absolute;
  top: 42px;
  right: 0;
  z-index: 1;
  width: 310px;
  pointer-events: none;
}

.wa-hero-art svg {
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
  filter: drop-shadow(0 18px 25px rgba(168, 119, 51, .12));
  animation: wa-float 7s ease-in-out infinite;
}

/* ---------- 查询卡片 ---------- */
.st-key-query_card {
  padding: 21px 24px 22px;
  margin-bottom: 6px;
  background: rgba(255, 253, 248, .93);
  border: 1px solid rgba(255, 255, 255, .95);
  border-radius: 26px;
  box-shadow:
    0 24px 70px rgba(95, 73, 35, .11),
    0 3px 10px rgba(95, 73, 35, .04);
  backdrop-filter: blur(16px);
}

.st-key-query_card [data-testid="stWidgetLabel"] p {
  margin-bottom: 0;
  color: #465366;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: .02em;
}

.st-key-query_card [data-testid="stSelectbox"] div[data-baseweb="select"] > div {
  min-height: 49px;
  color: #2f3b4d;
  font-weight: 600;
  background: var(--wa-soft-paper);
  border: 1px solid var(--wa-line);
  border-radius: 14px;
  box-shadow: none;
}

.st-key-query_card [data-testid="stSelectbox"] div[data-baseweb="select"] > div:focus-within {
  border-color: #e6a43a;
  box-shadow: 0 0 0 3px rgba(241, 170, 62, .2);
}

/* 日期选择胶囊：第一行关键词加粗，第二行显示具体日期。 */
.st-key-query_card [data-testid="stButtonGroup"] button {
  min-height: 66px !important;
  padding-top: .58rem !important;
  padding-bottom: .58rem !important;
  font-size: 13px !important;
  line-height: 1.35 !important;
  border-radius: 16px !important;
}

.st-key-query_card [data-testid="stButtonGroup"] button p {
  margin: 0 !important;
}

.st-key-query_card [data-testid="stButtonGroup"] button strong {
  font-size: 15px;
  font-weight: 750;
}

.st-key-query_card [data-testid="stFormSubmitButton"] button {
  min-height: 49px;
  color: #3b2b15;
  font-weight: 800;
  letter-spacing: .02em;
  background: linear-gradient(135deg, #ffd46d 0%, #f7b74a 58%, #f1a539 100%);
  border: 0;
  border-radius: 14px;
  box-shadow:
    0 12px 24px rgba(222, 154, 47, .28),
    inset 0 1px 0 rgba(255, 255, 255, .46);
  transition: transform .2s ease, box-shadow .2s ease, filter .2s ease;
}

.st-key-query_card [data-testid="stFormSubmitButton"] button:hover:not(:disabled) {
  color: #3b2b15;
  border: 0;
  filter: saturate(1.04);
  box-shadow:
    0 15px 27px rgba(222, 154, 47, .33),
    inset 0 1px 0 rgba(255, 255, 255, .46);
  transform: translateY(-2px);
}

.st-key-query_card [data-testid="stFormSubmitButton"] button:disabled {
  color: rgba(59, 43, 21, .62);
  background: linear-gradient(135deg, #f4ddae 0%, #efd19a 100%);
  box-shadow: none;
}

/* ---------- 空状态 ---------- */
.wa-empty {
  padding: 40px 24px 39px;
  margin-top: 18px;
  text-align: center;
  background: rgba(255, 253, 248, .5);
  border: 1.5px dashed rgba(156, 131, 91, .3);
  border-radius: 26px;
}

.wa-empty-icon {
  display: inline-grid;
  place-items: center;
  width: 76px;
  height: 76px;
  margin-bottom: 11px;
  font-size: 38px;
  line-height: 1;
  background: #fff1d5;
  border-radius: 25px;
  box-shadow: 0 10px 22px rgba(175, 132, 63, .1);
}

.wa-empty h3 {
  margin: 0 0 7px;
  color: #334054;
  font-size: 21px;
  font-weight: 780;
  letter-spacing: -.01em;
}

.wa-empty p {
  margin: 0;
  color: #717b8a;
  font-size: 15px;
}

/* ---------- 结果 ---------- */
.wa-result {
  display: flex;
  flex-direction: column;
  gap: 17px;
  margin-top: 18px;
  animation: wa-rise .42s ease both;
}

.wa-weather {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 22px;
  padding: 23px 28px;
  overflow: hidden;
  color: #fffdf8;
  background: linear-gradient(125deg, #2d3e56 0%, #3b536e 56%, #536e83 100%);
  border-radius: 25px;
  box-shadow: 0 22px 46px rgba(40, 59, 82, .18);
}

.wa-weather::before {
  position: absolute;
  top: -150px;
  right: -62px;
  width: 280px;
  height: 280px;
  pointer-events: none;
  content: "";
  background: radial-gradient(circle, rgba(255, 213, 119, .4), transparent 68%);
  border-radius: 50%;
}

.wa-weather::after {
  position: absolute;
  bottom: -120px;
  left: 34%;
  width: 230px;
  height: 230px;
  pointer-events: none;
  content: "";
  background: radial-gradient(circle, rgba(159, 210, 206, .18), transparent 69%);
  border-radius: 50%;
}

.wa-weather-copy,
.wa-weather-details {
  position: relative;
  z-index: 1;
}

.wa-weather-place {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  margin-bottom: 8px;
  color: #fffdf7;
  font-size: 19px;
  font-weight: 750;
  letter-spacing: .02em;
}

.wa-weather-date {
  color: #ffd37b;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: .01em;
}

.wa-weather-temps {
  display: flex;
  align-items: center;
  gap: 20px;
}

.wa-temp {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.wa-temp-label {
  color: rgba(245, 248, 250, .72);
  font-size: 13px;
  white-space: nowrap;
}

.wa-temp strong {
  color: #fffdf8;
  font-size: 33px;
  font-weight: 760;
  line-height: 1.15;
  letter-spacing: -.025em;
}

.wa-temp-day strong {
  color: #ffd47c;
}

.wa-temp-unit {
  margin-left: 1px;
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0;
}

.wa-temp-divider {
  width: 1px;
  height: 27px;
  background: rgba(255, 255, 255, .19);
}

.wa-weather-details {
  display: flex;
  gap: 10px;
  align-items: stretch;
}

.wa-weather-chip {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 108px;
  padding: 9px 13px;
  background: rgba(255, 255, 255, .1);
  border: 1px solid rgba(255, 255, 255, .14);
  border-radius: 15px;
  backdrop-filter: blur(8px);
}

.wa-weather-chip-icon {
  font-size: 21px;
  line-height: 1;
}

.wa-weather-chip small {
  display: block;
  margin-bottom: 1px;
  color: rgba(242, 247, 250, .64);
  font-size: 11px;
  line-height: 1.4;
}

.wa-weather-chip strong {
  display: block;
  color: #fffdf8;
  font-size: 15px;
  font-weight: 680;
  line-height: 1.45;
  white-space: nowrap;
}

.wa-advice-heading {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  margin: 3px 3px 0;
}

.wa-advice-heading h2 {
  margin: 0;
  padding: 0;
  color: #2f3d51;
  font-family: inherit;
  font-size: 19px;
  font-weight: 780;
  letter-spacing: -.005em;
}

.wa-advice-heading p {
  margin: 0;
  color: #8b8579;
  font-size: 13px;
}

.wa-advice-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 11px;
}

.wa-advice-card {
  --accent: #ce8b26;
  --soft: #fff0d5;
  position: relative;
  display: flex;
  gap: 15px;
  padding: 20px 21px;
  overflow: hidden;
  background: linear-gradient(140deg, #fffdf8 0%, #fffaf0 100%);
  border: 1px solid rgba(140, 116, 77, .11);
  border-radius: 22px;
  box-shadow: 0 10px 26px rgba(107, 83, 44, .06);
}

.wa-advice-card::after {
  position: absolute;
  right: -34px;
  bottom: -48px;
  width: 136px;
  height: 136px;
  pointer-events: none;
  content: "";
  background: var(--soft);
  border-radius: 50%;
  opacity: .72;
}

.wa-advice-card.wa-bottom {
  --accent: #438d71;
  --soft: #dff2e7;
}

.wa-advice-card.wa-shoes {
  --accent: #467faf;
  --soft: #e0eff9;
}

.wa-advice-card.wa-accessories {
  --accent: #a46b99;
  --soft: #f5e4ef;
}

.wa-advice-icon {
  display: grid;
  flex: 0 0 auto;
  place-items: center;
  width: 46px;
  height: 46px;
  font-size: 23px;
  line-height: 1;
  background: var(--soft);
  border-radius: 15px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, .5);
}

.wa-advice-content {
  position: relative;
  z-index: 1;
  min-width: 0;
}

.wa-advice-category {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 6px;
  color: var(--accent);
  font-size: 13px;
  font-weight: 800;
  line-height: 1.5;
  letter-spacing: .12em;
}

.wa-advice-category::after {
  width: 24px;
  height: 1px;
  content: "";
  background: var(--accent);
  opacity: .35;
}

.wa-advice-recommendation {
  margin: 0;
  color: #283548;
  font-size: 18px;
  font-weight: 750;
  line-height: 1.58;
  overflow-wrap: anywhere;
}

.wa-advice-reason {
  padding-top: 10px;
  margin: 10px 0 0;
  color: #667181;
  font-size: 13.5px;
  line-height: 1.82;
  overflow-wrap: anywhere;
  border-top: 1px dashed rgba(105, 107, 110, .18);
}

/* ---------- 错误状态与页脚 ---------- */
.wa-message {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 24px 26px;
  margin-top: 18px;
  background: #fffdf8;
  border: 1px solid rgba(184, 140, 73, .17);
  border-radius: 25px;
  box-shadow: 0 14px 40px rgba(107, 83, 44, .06);
  animation: wa-rise .35s ease both;
}

.wa-message-icon {
  display: grid;
  flex: 0 0 auto;
  place-items: center;
  width: 48px;
  height: 48px;
  font-size: 24px;
  background: #fff0d7;
  border-radius: 16px;
}

.wa-message-body {
  min-width: 0;
}

.wa-message h3 {
  margin: 0 0 5px;
  padding: 0;
  color: #354256;
  font-family: inherit;
  font-size: 18px;
  font-weight: 770;
}

.wa-message p {
  margin: 0;
  color: #6b7281;
  font-size: 14.5px;
  line-height: 1.78;
  overflow-wrap: anywhere;
  white-space: pre-line;
}

.wa-message-meta {
  display: inline-block;
  padding: 4px 11px;
  margin-top: 9px;
  color: #946521;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: .035em;
  background: #fff3db;
  border-radius: 999px;
}

.wa-footer {
  padding: 0 8px;
  margin-top: 24px;
  color: #8a8378;
  font-size: 12.5px;
  line-height: 1.8;
  text-align: center;
}

@keyframes wa-float {
  0%, 100% { transform: translateY(0) rotate(0); }
  50% { transform: translateY(-6px) rotate(1deg); }
}

@keyframes wa-rise {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 920px) {
  .wa-hero-copy {
    max-width: calc(100% - 230px);
  }

  .wa-hero-art {
    right: -12px;
    width: 260px;
  }
}

@media (max-width: 760px) {
  .block-container {
    padding: 1rem 1rem 1.2rem !important;
  }

  .wa-hero {
    min-height: 0;
  }

  .wa-hero-copy {
    max-width: none;
    padding-top: 36px;
  }

  .wa-hero-art {
    display: none;
  }

  .wa-top-badge {
    display: none;
  }

  .wa-lead {
    margin-top: 15px;
    font-size: 14.5px;
  }

  .st-key-query_card {
    padding: 18px 16px 19px;
    border-radius: 22px;
  }

  .st-key-query_card [data-testid="stHorizontalBlock"] {
    flex-direction: column;
    align-items: stretch;
    gap: .8rem;
  }

  .st-key-query_card [data-testid="stColumn"] {
    width: 100% !important;
    flex: 1 1 100% !important;
    min-width: 0 !important;
  }

  .wa-weather {
    flex-direction: column;
    align-items: flex-start;
    padding: 21px 20px;
    border-radius: 22px;
  }

  .wa-weather-details {
    width: 100%;
  }

  .wa-weather-chip {
    flex: 1 1 0;
  }

  .wa-advice-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .wa-empty {
    padding: 34px 18px;
  }
}

@media (max-width: 480px) {
  .wa-weather-temps {
    flex-wrap: wrap;
    gap: 4px 14px;
  }

  .wa-temp-divider {
    display: none;
  }

  .wa-temp strong {
    font-size: 29px;
  }

  .wa-weather-chip {
    min-width: 0;
    padding: 8px 10px;
  }

  .wa-advice-heading {
    flex-direction: column;
    gap: 2px;
  }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .01ms !important;
  }
}
</style>
"""


HERO_HTML = """
<header class="wa-hero">
  <div class="wa-topbar">
    <div class="wa-brand">
      <span class="wa-brand-icon" aria-hidden="true">☀</span>
      <span>晴日穿搭</span>
    </div>
    <span class="wa-top-badge">天气 × 穿搭小助手</span>
  </div>

  <div class="wa-hero-copy">
    <div class="wa-eyebrow"><span aria-hidden="true">☀</span> 你的随身天气穿搭小助手</div>
    <h1 class="wa-title">出门穿什么，<br><span class="wa-accent">先问问天气。</span></h1>
    <p class="wa-lead">选好城市和日期，我们结合温度、天气与风力，把今天的穿搭灵感轻轻送到你手边。</p>
  </div>

  <div class="wa-hero-art" aria-hidden="true">
    <svg viewBox="0 0 320 250" role="presentation">
      <circle cx="158" cy="118" r="108" fill="#fff0c9" opacity=".7"/>
      <g stroke="#f1ad3f" stroke-width="6" stroke-linecap="round">
        <path d="M158 34V19"/><path d="M158 202v15"/><path d="M74 118H59"/><path d="M242 118h15"/>
        <path d="m99 59-11-11"/><path d="m217 177 11 11"/><path d="m217 59 11-11"/><path d="m99 177-11 11"/>
        <path d="m117 40-5-14"/><path d="m199 40 5-14"/><path d="m117 196-5 14"/><path d="m199 196 5 14"/>
        <path d="M78 79 66 67"/><path d="M238 79l12-12"/><path d="M78 157l-12 12"/><path d="M238 157l12 12"/>
      </g>
      <circle cx="158" cy="118" r="56" fill="url(#sunGlow)"/>
      <circle cx="158" cy="118" r="56" fill="none" stroke="#f6b64c" stroke-width="2" opacity=".55"/>
      <circle cx="140" cy="111" r="4.2" fill="#8e6225"/>
      <circle cx="176" cy="111" r="4.2" fill="#8e6225"/>
      <ellipse cx="129" cy="127" rx="8" ry="4.5" fill="#f39a62" opacity=".68"/>
      <ellipse cx="187" cy="127" rx="8" ry="4.5" fill="#f39a62" opacity=".68"/>
      <path d="M144 128c8 10 20 10 28 0" fill="none" stroke="#8e6225" stroke-width="4" stroke-linecap="round"/>
      <g fill="#fffdf8">
        <circle cx="214" cy="186" r="23"/><circle cx="244" cy="170" r="31"/>
        <circle cx="274" cy="190" r="23"/><rect x="214" y="180" width="60" height="34" rx="17"/>
      </g>
      <path d="M107 82c4-7 13-7 17 0M190 51c3-5 10-5 13 0" fill="none" stroke="#fffdf8" stroke-width="3.5" stroke-linecap="round" opacity=".9"/>
      <path d="m47 165 2.5 7.5L57 175l-7.5 2.5L47 185l-2.5-7.5L37 175l7.5-2.5z" fill="#f4b74f"/>
      <circle cx="281" cy="73" r="5" fill="#f7c568"/>
      <circle cx="263" cy="47" r="3.5" fill="#f6b64c" opacity=".7"/>
      <defs>
        <linearGradient id="sunGlow" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#ffe08a"/>
          <stop offset="1" stop-color="#f7ae43"/>
        </linearGradient>
      </defs>
    </svg>
  </div>
</header>
"""


EMPTY_HTML = """
<div class="wa-empty">
  <div class="wa-empty-icon" aria-hidden="true">🧥</div>
  <h3>出门想穿得刚刚好？</h3>
  <p>选好城市和日期，点一下「看看怎么穿」，我就去帮你看天气～</p>
</div>
"""


def _escape(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _human_date(iso_date: Any) -> str:
    try:
        parsed = date.fromisoformat(str(iso_date))
    except (TypeError, ValueError):
        return str(iso_date or "")
    return f"{parsed.month}月{parsed.day}日 · {WEEKDAY_NAMES[parsed.weekday()]}"


def _temperature_text(value: Any) -> str:
    if isinstance(value, bool) or value is None or value == "":
        return "--"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "--"
    if not math.isfinite(number):
        return "--"
    if number.is_integer():
        return str(int(number))
    return f"{number:.1f}"


def _clean_error_message(message: Any) -> str:
    cleaned = str(message or "").strip()
    cleaned = re.sub(r"^❌\s*", "", cleaned)
    cleaned = re.sub(r"^\[(?:input|weather|ai|server)\]\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip() or "请稍后再试一次吧。"


def _render_empty_state() -> None:
    st.markdown(EMPTY_HTML, unsafe_allow_html=True)


def _render_error(message: Any, stage: Any = None) -> None:
    stage_label = STAGE_LABELS.get(str(stage)) if stage else None
    meta_html = (
        f'<span class="wa-message-meta">出错环节：{_escape(stage_label)}</span>'
        if stage_label
        else ""
    )
    markup = (
        '<div class="wa-message" role="alert">'
        '<div class="wa-message-icon" aria-hidden="true">🌦️</div>'
        '<div class="wa-message-body">'
        "<h3>这次没能拿到穿搭建议</h3>"
        f"<p>{_escape(_clean_error_message(message))}</p>"
        f"{meta_html}"
        "</div></div>"
    )
    st.markdown(markup, unsafe_allow_html=True)


def _render_result(result: dict[str, Any]) -> None:
    weather = result.get("weather") if isinstance(result.get("weather"), dict) else {}
    advice = result.get("advice") if isinstance(result.get("advice"), dict) else {}

    city = _escape(result.get("city") or "")
    date_text = _human_date(result.get("date") or weather.get("date") or "")
    daytime = _temperature_text(weather.get("day_temp"))
    nighttime = _temperature_text(weather.get("night_temp"))
    condition = _escape(weather.get("weather") or "暂无")
    wind = _escape(weather.get("wind") or "暂无")

    cards: list[str] = []
    for key, label, icon, css_name in ADVICE_ITEMS:
        item = advice.get(key)
        if not isinstance(item, dict):
            continue
        recommendation = _escape(item.get("recommendation") or "暂无建议")
        reason = str(item.get("reason") or "").strip()
        reason_html = (
            f'<p class="wa-advice-reason">{_escape(reason)}</p>' if reason else ""
        )
        cards.append(
            f'<article class="wa-advice-card wa-{css_name}">'
            f'<div class="wa-advice-icon" aria-hidden="true">{icon}</div>'
            '<div class="wa-advice-content">'
            f'<p class="wa-advice-category">{_escape(label)}</p>'
            f'<h4 class="wa-advice-recommendation">{recommendation}</h4>'
            f"{reason_html}"
            "</div></article>"
        )

    markup = (
        '<div class="wa-result">'
        '<section class="wa-weather" aria-label="天气概况">'
        '<div class="wa-weather-copy">'
        '<div class="wa-weather-place">'
        '<span aria-hidden="true">📍</span>'
        f"<span>{city}</span>"
        f'<span class="wa-weather-date">· {_escape(date_text)}</span>'
        "</div>"
        '<div class="wa-weather-temps">'
        '<div class="wa-temp wa-temp-day">'
        '<span class="wa-temp-label">白天最高</span>'
        f'<strong>{daytime}<span class="wa-temp-unit">℃</span></strong>'
        "</div>"
        '<span class="wa-temp-divider" aria-hidden="true"></span>'
        '<div class="wa-temp">'
        '<span class="wa-temp-label">夜间最低</span>'
        f'<strong>{nighttime}<span class="wa-temp-unit">℃</span></strong>'
        "</div></div></div>"
        '<div class="wa-weather-details">'
        '<div class="wa-weather-chip">'
        '<span class="wa-weather-chip-icon" aria-hidden="true">🌤️</span>'
        f"<div><small>天气</small><strong>{condition}</strong></div>"
        "</div>"
        '<div class="wa-weather-chip">'
        '<span class="wa-weather-chip-icon" aria-hidden="true">🍃</span>'
        f"<div><small>风向风力</small><strong>{wind}</strong></div>"
        "</div></div></section>"
        '<div class="wa-advice-heading">'
        "<h2>这份穿搭清单</h2><p>从上到下，都替你想到啦</p>"
        "</div>"
        f'<div class="wa-advice-grid">{"".join(cards)}</div>'
        "</div>"
    )
    st.markdown(markup, unsafe_allow_html=True)


def _render_footer() -> None:
    st.markdown(
        '<div class="wa-footer">🌻 天气数据来自高德，穿搭建议由 AI 生成，仅供出行参考。'
        "出门前也要记得看看窗外哦～</div>",
        unsafe_allow_html=True,
    )


def _render_query_form(config_ready: bool) -> tuple[str, str, bool]:
    today = datetime.now().date()
    keyword_to_date = {
        keyword: today + timedelta(days=offset)
        for keyword, offset in QUICK_DATE_OFFSETS
    }

    def date_label(keyword: str) -> str:
        target = keyword_to_date[keyword]
        return f"**{keyword}**  \n{target.month}月{target.day}日"

    with st.container(key="query_card"):
        with st.form(key="outfit_query_form", border=False, clear_on_submit=False):
            city_column, date_column, button_column = st.columns(
                [1.05, 2.25, 0.92],
                gap="medium",
                vertical_alignment="bottom",
            )

            with city_column:
                selected_city = st.selectbox(
                    "📍 想查哪个城市？",
                    options=list(CITY_MAP),
                    index=0,
                    format_func=lambda name: name.removesuffix("市"),
                    key="city_select",
                )

            with date_column:
                selected_date = st.pills(
                    "📅 想查哪一天？",
                    options=list(keyword_to_date),
                    default="明天",
                    format_func=date_label,
                    selection_mode="single",
                    required=True,
                    key="date_select",
                )

            with button_column:
                submitted = st.form_submit_button(
                    "看看怎么穿 →",
                    type="primary",
                    width="stretch",
                    disabled=not config_ready,
                )

    return selected_city, selected_date or "明天", submitted


def _failure_result(message: str, stage: str) -> dict[str, Any]:
    return {
        "ok": False,
        "stage": stage,
        "city": None,
        "date": None,
        "weather": None,
        "advice": None,
        "error": message,
    }


def main() -> None:
    st.set_page_config(
        page_title="晴日穿搭 · 出门穿什么？",
        page_icon=str(FAVICON_PATH),
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(CSS, unsafe_allow_html=True)

    config_error: str | None = None
    try:
        validate_required_settings()
    except ConfigError as exc:
        config_error = str(exc)

    st.markdown(HERO_HTML, unsafe_allow_html=True)
    if config_error:
        st.warning(f"配置还未就绪：{config_error}", icon="🔐")

    selected_city, selected_date, submitted = _render_query_form(config_error is None)

    if submitted:
        try:
            with st.spinner("正在看看天气、挑选合适的穿搭…"):
                result = get_outfit_advice(selected_city, selected_date)
        except ConfigError as exc:
            result = _failure_result(str(exc), "input")
        except Exception:
            logger.exception("Streamlit 穿搭查询发生未预期异常")
            result = _failure_result("服务暂时开小差了，请稍后再试一次。", "server")
        st.session_state["outfit_result"] = result

    result = st.session_state.get("outfit_result")
    if result is None:
        _render_empty_state()
    elif isinstance(result, dict) and result.get("ok"):
        _render_result(result)
    else:
        error_message = result.get("error") if isinstance(result, dict) else None
        stage = result.get("stage") if isinstance(result, dict) else None
        _render_error(error_message, stage)

    _render_footer()


main()
