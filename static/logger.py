import logging
import os
import sys
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_LOG_DIR = Path(os.environ.get("WEATHER_AGENT_LOG_DIR", str(_PROJECT_ROOT / "logs")))


def get_daily_logger():
    logger = logging.getLogger("DailyLogger")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    # 1. 控制台输出（保持之前的不飘红、无时间格式）
    console_handler = logging.StreamHandler(stream=sys.stdout)
    console_handler.setFormatter(logging.Formatter('%(message)s'))
    logger.addHandler(console_handler)

    # 2. 文件输出：按天分页
    # filename: 基础文件名
    # when='midnight': 每天午夜0点自动切割，生成新文件
    # backupCount=7: 自动保留最近7天的日志，超过7天的老文件会自动删除（防止占满硬盘）
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    file_handler = TimedRotatingFileHandler(
        filename=str(_LOG_DIR / "app.log"),
        when="midnight",
        interval=1,
        backupCount=7,
        encoding="utf-8"
    )

    # 设置切割后的文件后缀格式，最终生成的文件名会变成类似：app.log.2026-11-22
    file_handler.suffix = "%Y-%m-%d"
    file_handler.setFormatter(logging.Formatter('%(message)s'))

    logger.addHandler(file_handler)
    return logger


logger = get_daily_logger()
