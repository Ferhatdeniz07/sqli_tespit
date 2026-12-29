"""SQL Injection tespit servisi.

Çalıştırma:  python -m uvicorn backend.main:app --port 8000
Arayüz    :  http://127.0.0.1:8000
API belgesi: http://127.0.0.1:8000/docs
"""
import csv
import io
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .detector import Detector

ON_YUZ = Path(__file__).resolve().parent.parent / "frontend"
durum: dict = {}


@asynccontextmanager
async def yasam(_: FastAPI):
    db.hazirla()
    durum["tespit"] = Detector()
    yield
    durum.clear()


app = FastAPI(title="SQL Injection Tespit API", version="1.0.0", lifespan=yasam)


class Girdi(BaseModel):
    sorgu: str = Field(max_length=5000, examples=["' OR 1=1 --"])


@app.middleware("http")
async def guvenlik_basliklari(istek, sonraki):
    y = await sonraki(istek)
    y.headers["X-Content-Type-Options"] = "nosniff"
    y.headers["X-Frame-Options"] = "DENY"
    if not istek.url.path.startswith(("/docs", "/redoc")):
        y.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return y


@app.post("/api/analiz", tags=["Analiz"], summary="Tam analiz")
def analiz(g: Girdi):
    """Saldırı var/yok, güven, tehlike seviyesi ve şüpheli unsurları döner; geçmişe kaydeder."""
    if not g.sorgu.strip():
        raise HTTPException(422, "Sorgu boş olamaz.")
    r = durum["tespit"].analiz(g.sorgu)
    r["id"] = db.ekle(r)
    return r


@app.post("/api/hizli-kontrol", tags=["Analiz"], summary="Yazarken hafif ön kontrol")
def hizli(g: Girdi):
    """Yalnız 28 yapısal özellik ve kurallar kullanılır; kayıt tutulmaz."""
    return durum["tespit"].hizli(g.sorgu)


@app.get("/api/gecmis", tags=["Geçmiş"], summary="Geçmişi listele, ara, filtrele")
def gecmis(arama: str = Query("", max_length=200), sonuc: Literal["hepsi", "saldiri", "normal"] = "hepsi",
           seviye: Literal["", "Güvenli", "Düşük", "Orta", "Yüksek", "Kritik"] = "",
           sayfa: int = Query(1, ge=1), boyut: int = Query(20, ge=1, le=200)):
    return db.listele(arama, sonuc, seviye, sayfa, boyut)


@app.get("/api/gecmis/csv", tags=["Geçmiş"], summary="Geçmişi CSV indir")
def gecmis_csv():
    tampon = io.StringIO()
    w = csv.writer(tampon, delimiter=";")
    w.writerow(["id", "zaman", "sorgu", "sonuc", "guven", "seviye", "risk_puani", "kategoriler"])
    for k in db.listele(boyut=100000)["kayitlar"]:
        # Excel'in hücreyi formül sanmasını önle (=, +, -, @ ile başlayan metin)
        s = "'" + k["sorgu"] if k["sorgu"][:1] in "=+-@\t\r" else k["sorgu"]
        w.writerow([k["id"], k["zaman"], s, "SQLi" if k["saldiri"] else "Normal", k["guven"],
                    k["seviye"], k["risk_puani"], k["kategoriler"]])
    return Response("\ufeff" + tampon.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=analiz_gecmisi.csv"})


@app.delete("/api/gecmis", tags=["Geçmiş"], summary="Geçmişi tamamen temizle")
def gecmis_temizle():
    return {"silinen": db.temizle()}


@app.delete("/api/gecmis/{kimlik}", tags=["Geçmiş"], summary="Tek kaydı sil")
def gecmis_sil(kimlik: int):
    if not db.sil(kimlik):
        raise HTTPException(404, "Kayıt bulunamadı.")
    return {"silinen": 1}


@app.get("/api/modeller", tags=["Model"], summary="Tüm modellerin performans metrikleri")
def modeller():
    return durum["tespit"].meta


@app.get("/api/saglik", tags=["Sistem"], summary="Servis durumu")
def saglik():
    d = durum["tespit"]
    return {"durum": "çalışıyor", "model": d.meta["modeller"][d.en_iyi]["ad"]}


app.mount("/", StaticFiles(directory=ON_YUZ, html=True), name="arayuz")
