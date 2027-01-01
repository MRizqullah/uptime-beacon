#!/usr/bin/env python3
"""External heartbeat beacon check (runs inside GitHub Actions).

Reads the last heartbeat (hb.txt on the hb branch), compares it with now and
messages the owner on Telegram when the laptop has gone quiet for longer than
STALE_SECONDS. Throttled to one alert per hour while down, plus one recovery
message. Never prints the bot token.
"""
import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request


def tg_send(token: str, chat: str, text: str) -> bool:
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage", data=data
    )
    try:
        body = urllib.request.urlopen(req, timeout=25).read().decode()
        return '"ok":true' in body.replace(" ", "")
    except Exception as exc:  # noqa: BLE001 - report, never crash the audit line
        print(f"telegram-send-failed: {type(exc).__name__}")
        return False


MAINT_URL = "https://raw.githubusercontent.com/MRizqullah/uptime-beacon/main/maintenance.json"


def maintenance_suppressing(now: int) -> bool:
    """True while an announced maintenance window is open (beacon on main).

    The beacon is written off the laptop so it stays readable while the laptop is
    down inside the window (that is what the window is for).  Honoured only while
    `active` is true AND now < hard_end_ts, so a beacon nobody cleared expires."""
    try:
        req = urllib.request.Request(MAINT_URL, headers={"User-Agent": "uptime-beacon-check"})
        doc = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
        hard = float(doc.get("hard_end_ts") or 0)
        return bool(doc.get("active")) and hard > now
    except Exception:  # noqa: BLE001 - no beacon readable = no suppression
        return False


def main() -> int:
    stale_s = int(os.environ.get("STALE_SECONDS", "900"))
    token = os.environ.get("TG_TOKEN", "")
    chat = os.environ.get("TG_CHAT", "")
    test = os.environ.get("TEST_MODE", "") == "true"
    prefix = "[TEST] " if test else ""

    now = int(time.time())
    ts = 0
    try:
        ts = int(open("hb.txt").read().strip())
    except Exception as exc:  # noqa: BLE001
        print(f"hb-unreadable: {type(exc).__name__}")

    age = now - ts if ts else 10**9
    sim = os.environ.get("SIMULATE_AGE_MIN", "").strip()
    if sim:
        age = int(float(sim)) * 60

    state = {"last_alert": 0, "down": False}
    if os.path.exists("alert_state.json"):
        try:
            state.update(json.load(open("alert_state.json")))
        except Exception:  # noqa: BLE001
            pass

    down = age > stale_s
    sent = ""
    suppressed = down and maintenance_suppressing(now)
    try:
        if suppressed:
            print("suppressed: maintenance window active — no alert")
        elif down and (not state["down"] or now - state["last_alert"] > 3600):
            mins = age // 60
            last = (
                datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(
                    "%Y-%m-%d %H:%M UTC"
                )
                if ts
                else "never"
            )
            msg = (
                f"\U0001f534 {prefix}Hermes laptop heartbeat STALE \u2014 no beat for "
                f"{mins} min (last beat {last}). External beacon (GitHub Actions) "
                f"detected it. Laptop off/asleep/offline or gateway down."
            )
            if token and chat and tg_send(token, chat, msg):
                sent = "down-alert"
            state["last_alert"] = now
            state["down"] = True
        elif not down and state["down"]:
            msg = f"\U0001f7e2 {prefix}Hermes laptop heartbeat is back \u2014 beacon recovered."
            if token and chat and tg_send(token, chat, msg):
                sent = "recovery"
            state["down"] = False
    finally:
        json.dump(state, open("alert_state.json", "w"))
        print(f"age={age}s threshold={stale_s}s down={down} sent={sent or 'none'}")

    # A stale heartbeat is a failure of the monitored thing, not of this check.
    return 0


if __name__ == "__main__":
    sys.exit(main())
