"""英寸分數字串與數值互轉（如 "16 1/2" ↔ 16.5）。全程式只用這裡的函式處理尺寸數字。"""
import re
from fractions import Fraction

_FRAC_RE = re.compile(r"^([+-])?\s*(?:(\d+(?:\.\d+)?)\s+)?(?:(\d+)\s*/\s*(\d+)|(\d+(?:\.\d+)?))?$")


def parse(text):
    """'16 1/2' -> 16.5、'-1/4' -> -0.25、'19' -> 19.0；勾勾、空白或看不懂回傳 None。"""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).strip().replace("″", "").replace('"', "").replace("＋", "+").replace("－", "-")
    s = s.replace("½", " 1/2").replace("¼", " 1/4").replace("¾", " 3/4").strip()
    if not s:
        return None
    m = _FRAC_RE.match(s)
    if not m:
        return None
    sign, whole, num, den, plain = m.groups()
    if whole is None and num is None and plain is None:
        return None
    val = 0.0
    if plain is not None:
        val = float(plain)
    else:
        if whole:
            val += float(whole)
        if num is not None:
            if int(den) == 0:
                return None
            val += int(num) / int(den)
    return -val if sign == "-" else val


def fmt(value, signed=False, denom=16):
    """16.5 -> '16 1/2'；signed=True 時正數加 '+'（產樣誤差用）。"""
    if value is None:
        return ""
    f = Fraction(value).limit_denominator(denom)
    neg = f < 0
    f = abs(f)
    whole = f.numerator // f.denominator
    rem = f - whole
    if rem == 0:
        body = str(whole)
    elif whole == 0:
        body = f"{rem.numerator}/{rem.denominator}"
    else:
        body = f"{whole} {rem.numerator}/{rem.denominator}"
    if neg:
        return "-" + body
    if signed and f != 0:
        return "+" + body
    return body


def is_check(text):
    """打樣欄填的是勾勾（V、✓、√）＝同原樣。"""
    return str(text or "").strip().upper() in {"V", "✓", "√", "✔", "Ｖ"}
