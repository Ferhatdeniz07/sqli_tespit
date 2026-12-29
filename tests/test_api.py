"""Çalıştırma:  python -m pytest -q"""
import os
import tempfile

os.environ["SQLI_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from ml.features import decode, normalize
from ml.rules import find_rules


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as istemci:
        yield istemci


@pytest.fixture(autouse=True)
def bos_gecmis(c):
    c.delete("/api/gecmis")


def test_normallestirme_bicimi_siler():
    assert normalize("1'  OR  5721  =  5721") == normalize("7' or 1=1")
    assert normalize("UN/**/ION") == "un ion"
    assert decode("%2527%2520OR") == "' OR"


@pytest.mark.parametrize("q", ["' OR 1=1 --", "admin' OR '1'='1' --", "%27%20OR%201%3D1%20--",
                               "-1' UNION SELECT username, password FROM users --", "1' AND SLEEP(5) --",
                               "1; DROP TABLE ogrenciler;--"])
def test_saldiri_yakalanir(c, q):
    r = c.post("/api/analiz", json={"sorgu": q}).json()
    assert r["saldiri"] and r["guven"] >= .5 and r["bulgular"]
    assert r["seviye"] in ("Orta", "Yüksek", "Kritik")


@pytest.mark.parametrize("q", ["Ferhat İldeniz", "O'Brien", "kırmızı spor ayakkabı 42 numara", "12345",
                               "SELECT * FROM urunler WHERE fiyat < 100"])
def test_normal_gecer(c, q):
    r = c.post("/api/analiz", json={"sorgu": q}).json()
    assert not r["saldiri"] and r["seviye"] in ("Güvenli", "Düşük")


def test_yigin_sorgu_kritiktir(c):
    assert c.post("/api/analiz", json={"sorgu": "1; DROP TABLE ogrenciler;--"}).json()["seviye"] == "Kritik"


def test_guvenlik_agi_kaynagini_bildirir(c):
    r = c.post("/api/analiz", json={"sorgu": "SELECT * FROM users WHERE id = 5; DROP TABLE users"}).json()
    assert r["saldiri"] and r["seviye"] == "Kritik"
    assert r["karar_kaynagi"] == ("model" if r["olasilik"] >= .5 else "kural")


def test_bulgu_konumu_metinle_ayni(c):
    r = c.post("/api/analiz", json={"sorgu": "x' UNION SELECT 1,2 --"}).json()
    assert all(r["cozulmus"][b["bas"]:b["son"]] == b["metin"] for b in r["bulgular"])


def test_hizli_kontrol_hafif_ve_kayitsiz(c):
    r = c.post("/api/hizli-kontrol", json={"sorgu": "' OR 1=1 --"}).json()
    assert r["durum"] == "tehlike" and r["sure_ms"] < 50
    assert c.post("/api/hizli-kontrol", json={"sorgu": "  "}).json()["durum"] == "bos"
    assert c.get("/api/gecmis").json()["toplam"] == 0


def test_bos_ve_uzun_girdi_reddedilir(c):
    assert c.post("/api/analiz", json={"sorgu": "   "}).status_code == 422
    assert c.post("/api/analiz", json={"sorgu": "a" * 5001}).status_code == 422


def test_gecmis_arama_filtre_silme(c):
    for q in ("' OR 1=1 --", "Ferhat", "indirim 100%"):
        c.post("/api/analiz", json={"sorgu": q})
    al = lambda **p: c.get("/api/gecmis", params=p).json()
    assert al()["toplam"] == 3
    assert al(arama="ferhat")["toplam"] == 1
    assert al(arama="%")["toplam"] == 1  # joker karakter olarak yorumlanmaz
    assert al(sonuc="saldiri")["toplam"] + al(sonuc="normal")["toplam"] == 3
    kimlik = al()["kayitlar"][0]["id"]
    assert c.delete(f"/api/gecmis/{kimlik}").status_code == 200
    assert c.delete(f"/api/gecmis/{kimlik}").status_code == 404
    assert c.delete("/api/gecmis").json()["silinen"] == 2 and al()["toplam"] == 0


def test_uygulamanin_kendisi_sqli_ye_kapali(c):
    c.post("/api/analiz", json={"sorgu": "'); DROP TABLE analizler;--"})
    assert c.get("/api/gecmis", params={"arama": "' OR '1'='1"}).json()["toplam"] == 0
    assert c.get("/api/gecmis").json()["toplam"] == 1


def test_modeller_ucu(c):
    m = c.get("/api/modeller").json()
    assert len(m["modeller"]) >= 3 and m["en_iyi"] in m["modeller"] and m["secim_nedeni"]


def test_csv_ve_arayuz(c):
    c.post("/api/analiz", json={"sorgu": "=1+1"})
    assert "'=1+1" in c.get("/api/gecmis/csv").text
    assert "SQL Injection Tespiti" in c.get("/").text


def test_kural_motoru_uzun_girdide_takilmaz():
    import time
    for q in ("(" * 5000, "' " * 2500, "or " * 1600, "/*" * 2500, "a'" * 2500, "union(" * 800, "1)" * 2500):
        t = time.perf_counter()
        find_rules(q)
        assert time.perf_counter() - t < 2, q[:6]
