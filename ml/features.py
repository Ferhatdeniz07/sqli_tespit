"""Metin normalleştirme ve elle tasarlanmış özellikler.

Hem eğitim hem de servis aynı dosyayı kullanır; böylece eğitimde görülen
dönüşüm ile canlı tahminde uygulanan dönüşüm birebir aynı olur.
"""
import html
import math
import re
import unicodedata
from collections import Counter
from urllib.parse import unquote

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from .rules import find_rules

_PCT = re.compile(r"%[0-9a-fA-F]{2}")
_VERSIONED = re.compile(r"/\*!\d*(.*?)\*/", re.S)
_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_HEX = re.compile(r"\b0x[0-9a-f]+\b")
_NUM = re.compile(r"\d+(?:\.\d+)?")
_SPACE = re.compile(r"\s+")
_AROUND = re.compile(r"\s*([^\w\s])\s*")


def decode(text: str) -> str:
    """URL ve HTML kodlamasını çözer (çift kodlamaya karşı en çok 3 tur)."""
    text = unicodedata.normalize("NFKC", str(text))
    for _ in range(3):
        new = text
        if _PCT.search(new):
            new = unquote(new.replace("+", " "), errors="replace")
        new = html.unescape(new)
        if new == text:
            break
        text = new
    return text.replace("\x00", "")


def normalize(text: str) -> str:
    """Yazım biçimi izlerini (harf boyu, boşluk, sayı değeri) siler.

    "1'  OR  5721  =  5721"  ->  "0' or 0=0"
    """
    t = decode(text)
    t = _VERSIONED.sub(r" \1 ", t)
    t = _COMMENT.sub(" ", t)
    t = t.lower().replace("i̇", "i")
    t = _HEX.sub("0", t)
    t = _NUM.sub("0", t)
    t = _AROUND.sub(r"\1", t)
    return _SPACE.sub(" ", t).strip()


def template(text: str) -> str:
    """Aynı saldırı şablonunun kopyalarını tek anahtarda toplar (bölme için)."""
    t = normalize(text)
    return re.sub(r"(['\"%(])[a-z]{4}(?=\W|$)", r"\1w", t)


FEATURE_NAMES = [
    "uzunluk_log", "tek_tirnak", "cift_tirnak", "tirnak_dengesiz", "parantez_fark",
    "noktali_virgul", "yorum_isareti", "esittir", "ozel_karakter_orani", "rakam_orani",
    "entropi", "sql_anahtar_kelime", "mantiksal_baglac", "fonksiyon_cagrisi",
    "tam_ifade_baslangici", "tirnak_sonrasi_mantik", "kural_totoloji", "kural_union",
    "kural_yigin_sorgu", "kural_zaman", "kural_hata", "kural_sema", "kural_sistem",
    "kural_kodlama", "kural_kacis", "kural_kosul", "kural_order_by", "kural_toplam",
]

_KW = re.compile(
    r"\b(select|union|insert|update|delete|drop|alter|create|exec|execute|from|where|having|"
    r"group\s+by|order\s+by|like|between|null|case|when|cast|convert|declare|truncate)\b", re.I)
_LOGIC = re.compile(r"\b(or|and|xor|not)\b|\|\||&&", re.I)
_FUNC = re.compile(r"\b[a-z_][\w.$]*\s*\(", re.I)
_STMT = re.compile(r"^\s*(select|insert|update|delete|create|alter|drop|with)\b", re.I)
_QLOGIC = re.compile(r"['\"]\s*\)*\s*(or|and|union|\|\||\+|;|--|#|order|group|having|where)", re.I)
_CMT = re.compile(r"--|#|/\*")


def handcrafted(text: str) -> list[float]:
    raw = decode(text)
    n = max(len(raw), 1)
    cnt = Counter(raw)
    ent = -sum(c / n * math.log2(c / n) for c in cnt.values()) if raw else 0.0
    rules = Counter(r["kategori"] for r in find_rules(raw))
    q1, q2 = raw.count("'"), raw.count('"')
    special = sum(1 for c in raw if not c.isalnum() and not c.isspace())
    return [
        math.log1p(len(raw)), min(q1, 10), min(q2, 10), float(q1 % 2 or q2 % 2),
        min(abs(raw.count("(") - raw.count(")")), 6), min(raw.count(";"), 5),
        min(len(_CMT.findall(raw)), 5), min(raw.count("="), 10), special / n,
        sum(c.isdigit() for c in raw) / n, ent, min(len(_KW.findall(raw)), 12),
        min(len(_LOGIC.findall(raw)), 8), min(len(_FUNC.findall(raw)), 12),
        float(bool(_STMT.match(raw))), float(bool(_QLOGIC.search(raw))),
        *[float(rules.get(k, 0) > 0) for k in (
            "totoloji", "union", "yigin", "zaman", "hata", "sema", "sistem",
            "kodlama", "kacis", "kosul", "order_by")],
        min(sum(rules.values()), 10),
    ]


class HandcraftedFeatures(BaseEstimator, TransformerMixin):
    """scikit-learn boru hattına takılabilen 28 yapısal özellik."""

    def fit(self, X, y=None):
        self.n_features_in_ = 1
        return self

    def transform(self, X):
        return np.asarray([handcrafted(t) for t in X], dtype=np.float64)

    def get_feature_names_out(self, input_features=None):
        return np.asarray(FEATURE_NAMES, dtype=object)

    def __sklearn_is_fitted__(self):
        return True
