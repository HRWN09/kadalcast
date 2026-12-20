"""SMS-length text bulletins (English and Kannada) for forwarding over SMS, WhatsApp or voice.

Fishing communities often share one smartphone and forward messages, so each bulletin is short text:
* English: <= 160 characters, GSM-7 safe (no degree sign), i.e. a single SMS.
* Kannada: <= 140 characters (Unicode SMS = 70 chars per segment, so at most 2 segments).

Kannada wording should be reviewed by a native speaker with fishery outreach experience before field use.
"""
from __future__ import annotations

from datetime import datetime

import numpy as np

LEVEL_EN = {"none": "normal", "watch": "WATCH", "alert": "ALERT", "warning": "WARNING"}
LEVEL_KN = {"none": "ಸಾಮಾನ್ಯ", "watch": "ನಿಗಾ", "alert": "ಎಚ್ಚರ", "warning": "ಎಚ್ಚರಿಕೆ"}
GSM7 = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§"
           "¿abcdefghijklmnopqrstuvwxyzäöñüà")


def week_probs(p: list[float]) -> list[float]:
    """Mean daily probability for weeks 1-4."""
    a = np.asarray(p, float)
    return [float(a[7 * w: 7 * (w + 1)].mean()) for w in range(4)]


def _pct(v: float) -> str:
    return f"{round(100 * v):d}%"


def make_text(meta: dict, site_id: str, lang: str = "en") -> str:
    """Bulletin text. Weekly chances are the mean daily probability over each week, exactly as the app shows."""
    s = meta["sites"][site_id]
    d = datetime.strptime(meta["issued"], "%Y-%m-%d")
    w = [_pct(v) for v in week_probs(s["prob_mhw"])]
    pa = s.get("prob_alert", [0] * 28)
    level = s.get("now_level", "none")
    if lang == "kn":
        txt = (f"ಕಡಲ್‌ಕಾಸ್ಟ್ {d:%d/%m} {s['name_kn']}: ಸಮುದ್ರ {s['now_sst']:.1f}C ({s['now_ssta']:+.1f}). "
               f"ಉಷ್ಣ ಅಲೆ ಈಗ: {LEVEL_KN[level]}. ಸಾಧ್ಯತೆ ವಾರ1 {w[0]}, ವಾರ2 {w[1]}, ವಾರ3 {w[2]}, ವಾರ4 {w[3]}")
        return txt[:140]
    name = s["name"].split(" (")[0]
    txt = (f"KadalCast {d:%d%b} {name}: sea {s['now_sst']:.1f}C ({s['now_ssta']:+.1f}C vs normal). "
           f"Heatwave now: {LEVEL_EN[level]}. Chance wk1 {w[0]}, wk2 {w[1]}, wk3 {w[2]}, wk4 {w[3]}.")
    extra = f" Alert-level 2wk: {_pct(float(np.mean(pa[:14])))}."
    if len(txt) + len(extra) <= 160:
        txt += extra
    return txt[:160]


def is_gsm7(text: str) -> bool:
    return all(ch in GSM7 for ch in text)


def all_bulletins(meta: dict) -> dict[str, dict[str, str]]:
    return {sid: {"en": make_text(meta, sid, "en"), "kn": make_text(meta, sid, "kn")} for sid in meta["sites"]}
