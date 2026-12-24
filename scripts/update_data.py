"""Appends current readings from the public IMGW API to the archive in docs/data (JSON files).

Format:
  stations.json      {code: {n: name, r: river, w: province, x, y, a: alarm level, o: warning level,
                      q: gauge zero, km, c: [lower bounds of the low, medium and high zones]}}
  months/YYYY-MM.json {code: {t: [minutes since the start of the UTC month], v: [level in cm],
                      z: zone of each reading ('0'-'5', or '-' if unknown),
                      p: [[minute, alarm, warning], ...] - thresholds in force from that minute}}
  index.json         {min, max: first and last day, months: [...]}
Months and days follow Warsaw time. Needs only the standard library.
"""
import json
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

API_URL = "https://danepubliczne.imgw.pl/api/data/hydro"
DATA = Path(__file__).resolve().parent.parent / "docs" / "data"
WARSAW = ZoneInfo("Europe/Warsaw")
MAX_AGE = timedelta(hours=48)
MIN_READINGS = 300  # fewer means an API failure, not the real state of the network


def number(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if n != n or n in (float("inf"), float("-inf")):
        return None
    return int(n) if n.is_integer() else n


def read(path, default):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def write(path, data):
    """One station per line keeps git diffs small."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = (f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
            for k, v in sorted(data.items()))
    path.write_text("{\n" + ",\n".join(rows) + "\n}\n", "utf-8")


def month_of(when):
    return when.astimezone(WARSAW).strftime("%Y-%m")


def minute_in(month, when):
    start = datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc)
    return int((when - start).total_seconds() // 60)


def add_reading(month_data, code, minute, level, alarm, warning, zone="-"):
    """Appends a reading; returns False if it is already there or older than the last one."""
    s = month_data.setdefault(code, {"t": [], "v": [], "z": "", "p": []})
    if s["t"] and minute <= s["t"][-1]:
        return False
    s["t"].append(minute)
    s["v"].append(level)
    s["z"] += zone
    if not s["p"] or s["p"][-1][1:] != [alarm, warning]:
        s["p"].append([minute, alarm, warning])
    return True


def update_station(stations, row):
    s = stations.setdefault(str(row["id_stacji"]), {})
    province = (row.get("wojewodztwo") or "").strip("- ").capitalize()
    fresh = {
        "n": row.get("stacja"), "r": row.get("rzeka"), "w": province,
        "x": number(row.get("lon")) or None, "y": number(row.get("lat")) or None,
        "q": number(row.get("rzedna_zerawodowskazu")), "km": number(row.get("kilometr_biegu_rzeki")),
    }
    s.update({k: v for k, v in fresh.items() if v not in (None, "")})
    s["a"] = number(row.get("stan_alarmowy"))
    s["o"] = number(row.get("stan_ostrzegawczy"))
    return s


def write_index():
    months = sorted(p.stem for p in (DATA / "months").glob("*.json"))

    def edge(month, pick):
        minute = pick(m for s in read(DATA / "months" / f"{month}.json", {}).values() for m in s["t"])
        start = datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc)
        return (start + timedelta(minutes=minute)).astimezone(WARSAW).strftime("%Y-%m-%d")

    write(DATA / "index.json", {"min": edge(months[0], min), "max": edge(months[-1], max), "months": months})


def fetch():
    for attempt in range(5):
        try:
            with urllib.request.urlopen(API_URL, timeout=60) as response:
                return json.load(response)
        except (OSError, ValueError) as error:
            print(f"Attempt {attempt + 1}: {error}")
            time.sleep(20 * (attempt + 1))
    raise SystemExit("The IMGW API is not responding.")


def main():
    now = datetime.now(timezone.utc)
    stations = read(DATA / "stations.json", {})
    months, usable, added = {}, 0, 0
    for row in fetch():
        if not row.get("id_stacji"):
            continue
        s = update_station(stations, row)
        level = number(row.get("stan_wody"))
        try:  # the API gives time in UTC
            when = datetime.strptime(row["stan_wody_data_pomiaru"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        except (KeyError, TypeError, ValueError):
            continue
        if level is None or not -timedelta(hours=1) <= now - when <= MAX_AGE:
            continue
        usable += 1
        month = month_of(when)
        if month not in months:
            months[month] = read(DATA / "months" / f"{month}.json", {})
        added += add_reading(months[month], str(row["id_stacji"]), minute_in(month, when), level, s["a"], s["o"])
    if usable < MIN_READINGS:
        raise SystemExit(f"Only {usable} current readings - nothing saved.")
    write(DATA / "stations.json", stations)
    for month, data in months.items():
        write(DATA / "months" / f"{month}.json", data)
    write_index()
    print(f"Current readings: {usable}, added: {added}")


if __name__ == "__main__":
    main()
