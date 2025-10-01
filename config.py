# /opt/weightcontroller/bot/config.py
import os
from pathlib import Path

# Базовые пути
BASE_DIR = Path("/opt/weightcontroller")
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
DATA_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

# Токен бота (лучше задавать в unit-файле или через export)
BOT_TOKEN = os.environ.get("BOT_TOKEN")

# Время/таймзона
BOT_TZ = "Europe/Moscow"
REMINDER_HOUR = 7
REMINDER_MINUTE = 50

# Графика/фон
BG_PATH = ASSETS_DIR / "bg.png"

# Цвета/толщина линии графика
PLOT_LINE_COLOR = "#ff4fa3"      # розовый
PLOT_FILL_COLOR = "#ff4fa3"
PLOT_FILL_ALPHA = 0.12
PLOT_LINE_WIDTH = 3.0            # <<< этой константы не хватало >>>

# Пороги «давно не взвешивались» (в днях)
INACTIVITY_THRESHOLDS = (3, 7, 30)   # <<< этой константы тоже не хватало >>>

# Имя systemd-юнита (для подсказок)
SYSTEMD_UNIT = "weightbot.service"

