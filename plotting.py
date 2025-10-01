# /opt/weightcontroller/bot/plotting.py
import csv
from datetime import datetime, timedelta

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from telegram import InputFile
from telegram.ext import ContextTypes

from .storage import user_csv_path
from .config import DATA_DIR

# Пытаемся использовать монотонную интерполяцию PCHIP (без «перекрутов»).
try:
    from scipy.interpolate import PchipInterpolator  # type: ignore
except Exception:
    PchipInterpolator = None  # упадём на скользящее среднее


def _read_series(path):
    dates, weights = [], []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                dates.append(datetime.fromisoformat(r["date"]))
                weights.append(float(str(r["weight"]).replace(",", ".")))
            except Exception:
                continue
    return dates, weights


def _smooth_monotone(x_num: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Сглаживание PCHIP. Возвращает (x_smooth, y_smooth)."""
    # плотность точек для плавности, но с ограничением
    factor = int(max(10, min(40, len(x_num) * 3)))
    x_smooth = np.linspace(x_num.min(), x_num.max(), factor * len(x_num))
    interpolator = PchipInterpolator(x_num, y)  # монотонная кубическая интерполяция
    y_smooth = interpolator(x_smooth)
    return x_smooth, y_smooth


def _smooth_moving_average(y: np.ndarray, window: int) -> np.ndarray:
    """Мягкое скользящее среднее (без сильного сдвига фазы)."""
    w = max(1, int(window))
    if w % 2 == 0:
        w += 1  # нечётное окно
    kernel = np.ones(w) / w
    # «same» сохранит длину, края подравниваем отражением
    y_pad = np.pad(y, (w//2, w//2), mode="edge")
    y_ma = np.convolve(y_pad, kernel, mode="valid")
    return y_ma


async def send_chart(user_id: int, chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    path = user_csv_path(user_id)
    if not path.exists():
        await context.bot.send_message(chat_id, "Пока нет данных. Сначала внеси вес.")
        return

    dates, weights = _read_series(path)
    if not weights:
        await context.bot.send_message(chat_id, "Пока нет валидных записей.")
        return

    n = len(weights)
    x_num = mdates.date2num(dates)
    y = np.array(weights, dtype=float)

    # -------- СГЛАЖИВАНИЕ --------
    have_pchip = (PchipInterpolator is not None) and (n >= 5)
    use_ma = (not have_pchip) and (n >= 5)

    if have_pchip:
        # PCHIP — гладко и без выбросов
        xs, ys = _smooth_monotone(x_num, y)
        dates_plot = mdates.num2date(xs)
        weights_plot = ys
        draw_markers = n <= 40  # маркеры по исходным точкам
    elif use_ma:
        # fallback: мягкое скользящее среднее
        window = 3 if n < 10 else 5 if n < 25 else 7
        y_ma = _smooth_moving_average(y, window)
        dates_plot = dates
        weights_plot = y_ma
        draw_markers = True
    else:
        # мало точек — рисуем как есть
        dates_plot = dates
        weights_plot = y
        draw_markers = True

    # -------- ОФОРМЛЕНИЕ --------
    pink = "#ff2d7a"        # линия
    pink_fill = "#ff2d7a33" # полупрозрачная заливка

    fig, ax = plt.subplots(figsize=(12, 6), constrained_layout=True)

    ax.plot(
        dates_plot, weights_plot,
        linewidth=3 if n < 120 else 2,
        color=pink,
        solid_capstyle="round",
    )

    # маркеры по исходным точкам — аккуратно, небольшие
    if draw_markers:
        ax.plot(dates, weights, linestyle="none", marker="o", markersize=4, color=pink)

    # подкрашиваем под кривой
    ax.fill_between(dates_plot, weights_plot, y2=min(weights_plot.min(), y.min()) - 10,
                    color=pink_fill, alpha=0.35)

    # Ось X: аккуратные метки дат
    locator = mdates.AutoDateLocator(minticks=4, maxticks=10)
    formatter = mdates.ConciseDateFormatter(locator)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(formatter)

    # Чуть расширим X, чтобы крайние точки не липли
    if n == 1:
        d = dates[0]
        ax.set_xlim(d - timedelta(days=2), d + timedelta(days=2))
    else:
        x0, x1 = min(dates), max(dates)
        pad_days = max(1, int((x1 - x0).days * 0.03))
        ax.set_xlim(x0 - timedelta(days=pad_days), x1 + timedelta(days=pad_days))

    # Ось Y: динамический диапазон с небольшим полем
    y_min = float(min(y.min(), weights_plot.min()))
    y_max = float(max(y.max(), weights_plot.max()))
    if y_max == y_min:
        pad = 0.5
    else:
        pad = max(0.2, (y_max - y_min) * 0.07)
    ax.set_ylim(y_min - pad, y_max + pad)

    # Сетка, заголовок и подписи
    ax.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax.set_title("Динамика веса", fontsize=28, pad=8)
    ax.set_xlabel("Дата", fontsize=14)
    ax.set_ylabel("Вес", fontsize=14)

    # Подпишем последнее значение справа у фактической последней точки
    last_dt, last_w = dates[-1], weights[-1]
    ax.annotate(f"{last_w:.1f}",
                xy=(last_dt, last_w),
                xytext=(10, 0),
                textcoords="offset points",
                color=pink, fontsize=12, weight="bold",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.8),
                va="center")

    img_path = DATA_DIR / f"chart_{chat_id}.png"
    fig.savefig(img_path, dpi=170, bbox_inches="tight")
    plt.close(fig)

    await context.bot.send_photo(
        chat_id,
        photo=InputFile(img_path.open("rb"), filename=img_path.name)
    )

