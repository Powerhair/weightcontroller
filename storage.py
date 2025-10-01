import csv
from pathlib import Path
from datetime import datetime, date
from typing import Optional, Tuple, List
from .config import DATA_DIR

def user_csv_path(chat_id: int) -> Path:
    return DATA_DIR / f"{chat_id}.csv"

def stop_flag(chat_id: int) -> Path:
    return DATA_DIR / f"stop_{chat_id}.flag"

def is_stopped(chat_id: int) -> bool:
    return stop_flag(chat_id).exists()

def today_iso() -> str:
    return date.today().isoformat()

def _read_all_rows_raw(path: Path) -> List[List[str]]:
    rows: List[List[str]] = []
    if not path.exists():
        return rows
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append(row)
    return rows

def ensure_username_comment(chat_id: int, username: Optional[str]) -> None:
    """
    Если в CSV нет первой строки-комментария с username — добавим её.
    Формат:  # username=<name>
    """
    if not username:
        return
    path = user_csv_path(chat_id)
    if not path.exists():
        # создаём новый с комментом и заголовком
        with path.open("w", newline="", encoding="utf-8") as f:
            f.write(f"# username={username}\n")
            w = csv.writer(f)
            w.writerow(["date", "weight"])
        return
    # читаем всё
    rows = _read_all_rows_raw(path)
    if rows and len(rows[0]) >= 1 and str(rows[0][0]).startswith("# username="):
        return  # уже есть
    # добавим коммент в начало, сохраним остальное как есть
    with path.open("w", newline="", encoding="utf-8") as f:
        f.write(f"# username={username}\n")
        writer = csv.writer(f)
        for row in rows:
            writer.writerow(row)

def read_last_two_weights(chat_id: int) -> Tuple[Optional[Tuple[str, float]], Optional[Tuple[str, float]]]:
    path = user_csv_path(chat_id)
    if not path.exists():
        return None, None
    rows: List[Tuple[str, float]] = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                rows.append((r["date"], float(str(r["weight"]).replace(",", "."))))
            except Exception:
                continue
    if not rows:
        return None, None
    last = rows[-1]
    prev = rows[-2] if len(rows) >= 2 else None
    return last, prev

def read_all_weights(chat_id: int) -> List[Tuple[datetime, float]]:
    """
    Возвращает список (datetime, weight).
    Пропускает строки-комментарии (# ...) и гибко относится к заголовку.
    """
    path = user_csv_path(chat_id)
    out: List[Tuple[datetime, float]] = []
    if not path.exists():
        return out

    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header_done = False
        for row in reader:
            if not row:
                continue
            if str(row[0]).lstrip().startswith("#"):
                continue  # комментарии (# username=...)
            if not header_done:
                header_done = True
                if len(row) >= 2 and row[0].lower() == "date" and row[1].lower() == "weight":
                    continue
            try:
                dt = datetime.fromisoformat(row[0])
                w = float(str(row[1]).replace(",", "."))
            except Exception:
                continue
            out.append((dt, w))
    return out


def append_weight(chat_id: int, weight: float) -> Tuple[Optional[Tuple[str, float]], Optional[Tuple[str, float]]]:
    """
    Безопасно добавляет/обновляет запись 'date,weight'.
    Игнорирует строки-комментарии (# ...), корректно пропускает заголовок 'date,weight'.
    Перед записью создаёт .bak.
    """
    path = user_csv_path(chat_id)
    today = datetime.now().date().isoformat()

    # 1) читаем существующие данные НАДЁЖНО
    rows: List[Tuple[str, str]] = []  # ("YYYY-MM-DD", "85.60")
    if path.exists():
        with path.open("r", newline="", encoding="utf-8") as f:
            r = csv.reader(f)
            header_seen = False
            for row in r:
                if not row:
                    continue
                if str(row[0]).lstrip().startswith("#"):
                    # комментарии пропускаем
                    continue
                if not header_seen:
                    header_seen = True
                    # стандартный заголовок
                    if len(row) >= 2 and str(row[0]).lower() == "date" and str(row[1]).lower() == "weight":
                        continue
                if len(row) >= 2:
                    d = str(row[0]).strip()
                    w = str(row[1]).strip().replace(",", ".")
                    # лёгкая проверка веса
                    try:
                        float(w)
                    except Exception:
                        continue
                    rows.append((d, w))

    # 2) обновляем/добавляем сегодняшнюю строку
    if rows and rows[-1][0] == today:
        rows[-1] = (today, f"{float(weight):.2f}")
    else:
        rows.append((today, f"{float(weight):.2f}"))

    # 3) резервная копия
    if path.exists():
        bak = path.with_suffix(path.suffix + ".bak")
        try:
            import shutil
            shutil.copy2(path, bak)
        except Exception:
            pass  # не критично

    # 4) записываем файл с нормальным заголовком
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        # если нужен username — оставим коммент первой строкой
        # (если у тебя есть функция, которая пишет username — она пусть управляет этой строкой)
        # w.writerow([f"# username={username}"])
        w.writerow(["date", "weight"])
        for d, val in rows:
            w.writerow([d, val])

    last = (rows[-1][0], float(rows[-1][1])) if rows else None
    prev = (rows[-2][0], float(rows[-2][1])) if len(rows) >= 2 else None
    return last, prev


def export_report_txt_path(chat_id: int) -> Path:
    """
    Формирует ВРЕМЕННЫЙ TXT-отчёт (UTF-8) вида:
    2025-08-20 82.4
    2025-08-21 82.1
    (без username и заголовков)
    """
    src = user_csv_path(chat_id)
    dst = DATA_DIR / f"report_{chat_id}.txt"

    lines_out: List[str] = []
    if src.exists():
        with src.open("r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header_seen = False
            for row in reader:
                if not row:
                    continue
                if str(row[0]).lstrip().startswith("#"):
                    continue
                if not header_seen:
                    header_seen = True
                    if len(row) >= 2 and str(row[0]).lower() == "date" and str(row[1]).lower() == "weight":
                        continue
                if len(row) >= 2:
                    date_s = str(row[0]).strip()
                    weight_s = str(row[1]).strip().replace(",", ".")
                    lines_out.append(f"{date_s} {weight_s}")

    with dst.open("w", encoding="utf-8") as fo:
        fo.write("\n".join(lines_out))
    return dst

