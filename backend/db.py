"""SQLite geçmiş kaydı. Bütün sorgular parametrelidir: SQLi tespit eden
uygulamanın kendisi SQLi'ye açık olmamalıdır."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

YOL = Path(os.environ.get("SQLI_DB", Path(__file__).resolve().parent.parent / "data" / "gecmis.db"))


@contextmanager
def baglan():
    con = sqlite3.connect(YOL, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def hazirla():
    YOL.parent.mkdir(parents=True, exist_ok=True)
    with baglan() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS analizler (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT NOT NULL, sorgu TEXT NOT NULL,
            saldiri INTEGER NOT NULL, guven REAL NOT NULL, olasilik REAL NOT NULL,
            seviye TEXT NOT NULL, risk_puani INTEGER NOT NULL, kategoriler TEXT NOT NULL)""")


def ekle(r: dict) -> int:
    kat = ", ".join(dict.fromkeys(b["baslik"] for b in r["bulgular"]))
    with baglan() as c:
        return c.execute(
            "INSERT INTO analizler (zaman,sorgu,saldiri,guven,olasilik,seviye,risk_puani,kategoriler) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), r["sorgu"], int(r["saldiri"]),
             r["guven"], r["olasilik"], r["seviye"], r["risk_puani"], kat)).lastrowid


def _kosul(arama: str, sonuc: str, seviye: str):
    k, p = [], []
    if arama:
        kacis = arama.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        k.append("sorgu LIKE ? ESCAPE '\\'")
        p.append(f"%{kacis}%")
    if sonuc in ("saldiri", "normal"):
        k.append("saldiri = ?")
        p.append(int(sonuc == "saldiri"))
    if seviye:
        k.append("seviye = ?")
        p.append(seviye)
    return (" WHERE " + " AND ".join(k) if k else ""), p


def listele(arama="", sonuc="hepsi", seviye="", sayfa=1, boyut=20) -> dict:
    w, p = _kosul(arama, sonuc, seviye)  # w yalnızca sabit metinlerden oluşur
    with baglan() as c:
        toplam = c.execute(f"SELECT COUNT(*) FROM analizler{w}", p).fetchone()[0]
        satir = c.execute(f"SELECT * FROM analizler{w} ORDER BY id DESC LIMIT ? OFFSET ?",
                          [*p, boyut, (sayfa - 1) * boyut]).fetchall()
        oz = c.execute("SELECT COUNT(*), COALESCE(SUM(saldiri),0) FROM analizler").fetchone()
    return {"toplam": toplam, "sayfa": sayfa, "boyut": boyut,
            "kayitlar": [{**dict(s), "saldiri": bool(s["saldiri"])} for s in satir],
            "ozet": {"hepsi": oz[0], "saldiri": oz[1], "normal": oz[0] - oz[1]}}


def sil(kimlik: int) -> int:
    with baglan() as c:
        return c.execute("DELETE FROM analizler WHERE id = ?", (kimlik,)).rowcount


def temizle() -> int:
    with baglan() as c:
        return c.execute("DELETE FROM analizler").rowcount
