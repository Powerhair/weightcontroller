from __future__ import annotations
from datetime import datetime, timedelta
from random import choice

def generate_advice(history: list[tuple[datetime, float]]) -> str:
    """
    Простой, быстрый и внятный совет без ИИ-модели.
    Смотрим динамику последних 7–30 дней и даём короткую рекомендацию.
    """
    if not history:
        return "Начни с ежедневной записи веса — это самая полезная привычка 💡"

    history = sorted(history, key=lambda x: x[0])
    last = history[-1]
    window = history[-min(7, len(history)):]  # до недели

    start_w = window[0][1]
    end_w = window[-1][1]
    delta = round(end_w - start_w, 1)

    decreasing = end_w < start_w
    same = abs(delta) < 0.2

    if decreasing:
        options = [
            f"Отлично: {start_w:.1f} → {end_w:.1f} кг ({delta:+.1f}). Сохрани рутину сна и шагов, вода и белок — в приоритете.",
            f"Хорошая динамика ({delta:+.1f} за неделю). Не ускоряйся: дефицит небольшой, но стабильный — это лучшее.",
            f"Минус за неделю: {start_w:.1f} → {end_w:.1f}. Держись курса без резких ограничений 👍",
        ]
        return choice(options)

    if same:
        options = [
            "Вес держится на месте — это тоже прогресс. Добавь 10–15 минут активности и следи за «жидкими калориями».",
            "Плато — нормальная часть процесса. Чуть больше шагов и аккуратнее с перекусами вечером.",
            "Стабильность — ок. Проверь режим сна и воду, это часто незаметно сдвигает вес.",
        ]
        return choice(options)

    # рост веса
    options = [
        f"Небольшой рост ({start_w:.1f} → {end_w:.1f}, {delta:+.1f}). Убери 1–2 лишних перекуса и добавь прогулку 20 минут.",
        "Вес подрос — не страшно. Собери «тихий дефицит»: меньше сахара в напитках, немного больше шагов.",
        "Чуть-чуть набрали. Сделай 2–3 дня пораньше сон, вода 2–3 стакана днём, и контроль порций.",
    ]
    return choice(options)

