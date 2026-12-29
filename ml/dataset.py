"""Ham SQLiV3 veri setini okuma, onarma ve temizleme adımları."""
import csv
import json
from pathlib import Path

import pandas as pd

from .features import normalize, template

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SEED = 42


def load_raw() -> pd.DataFrame:
    """Dosyayı olduğu gibi okur. 'etiket' alanı bozuk satırlarda boş kalır."""
    rows = []
    with open(RAW / "SQLiV3.csv", encoding="utf-8", errors="replace", newline="") as f:
        for no, r in enumerate(csv.reader(f), 1):
            r = r + [""] * (4 - len(r))
            lab = r[1].strip()
            rows.append({"satir": no, "sorgu": r[0], "etiket": int(lab) if lab in ("0", "1") else None,
                         "ham_alanlar": r})
    df = pd.DataFrame(rows)
    df["etiket"] = df["etiket"].astype("Int64")
    return df


def repair(df: pd.DataFrame) -> pd.DataFrame:
    """Virgül yüzünden kayan satırlarda metni birleştirip etiketi geri bulur."""
    df = df.copy()
    for i in df.index[df["etiket"].isna()]:
        f = df.at[i, "ham_alanlar"]
        pos = max((k for k, v in enumerate(f) if v.strip() in ("0", "1") and k > 0), default=None)
        if pos:
            df.at[i, "sorgu"] = ",".join(f[:pos])
            df.at[i, "etiket"] = int(f[pos].strip())
    return df


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[tuple[str, int]]]:
    """Temizler; her adımda kaç satır kaldığını da döndürür."""
    log = [("Ham dosya", len(df))]
    df = repair(df)
    df = df[df["etiket"].notna()].copy()
    log.append(("Kayan satırlar onarıldı", len(df)))
    df["norm"] = df["sorgu"].map(normalize)
    df = df[(df["norm"] != "") & ~df["sorgu"].str.strip().str.upper().isin(["#NAME?", "#REF!", "#VALUE!"])]
    log.append(("Boş ve Excel hatası (#NAME?) satırlar atıldı", len(df)))
    df = df.drop_duplicates("sorgu")
    log.append(("Birebir tekrarlar atıldı", len(df)))
    # Tek/iki karakterlik 'saldırı' parçaları tek başına anlam taşımaz ('s', '1' ...)
    df = df[~((df["etiket"] == 1) & (df["norm"].str.fullmatch(r"\w{0,2}")))]
    log.append(("Anlamsız 1-2 harflik saldırı satırları atıldı", len(df)))
    anahtar = df["sorgu"].str.lower().str.replace(r"\s+", "", regex=True)
    cesit = df.groupby(anahtar)["etiket"].transform("nunique")
    df = df[cesit == 1].copy()
    log.append(("Çelişkili etiketler atıldı", len(df)))
    df["etiket"] = df["etiket"].astype(int)
    df["sablon"] = df["sorgu"].map(template)
    # "12345", "70a" gibi kısa normal girdilerin hepsi aynı şablona ("0", "0w") iner.
    # Gruplanırlarsa tamamı tek kümeye düşer; bu yüzden her biri kendi grubunda kalır.
    kisa = (df["etiket"] == 0) & (df["sablon"].str.len() <= 4)
    df.loc[kisa, "sablon"] = "kisa:" + df.loc[kisa, "sorgu"].str.strip().str.lower()
    return df.drop(columns=["ham_alanlar"]).reset_index(drop=True), log


def load_adversarial() -> pd.Series:
    """SQLiV5'te olup SQLiV3'te olmayan, WAF-A-MoLE ile gizlenmiş saldırılar."""
    v3 = set(load_raw()["sorgu"])
    with open(RAW / "SQLiV5.json", encoding="utf-8") as f:
        v5 = json.load(f)
    s = pd.Series([r["pattern"] for r in v5 if r["type"] == "sqli" and r["pattern"] not in v3])
    return s.drop_duplicates().reset_index(drop=True)


def load_field() -> pd.DataFrame:
    """Elle yazılmış, eğitimde hiç kullanılmayan saha testi."""
    return pd.read_csv(ROOT / "data" / "saha_testi.csv", dtype={"sorgu": str}, keep_default_na=False)
