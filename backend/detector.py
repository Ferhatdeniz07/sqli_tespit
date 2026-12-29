"""Eğitilmiş modelleri yükler; tam analiz ve hızlı kontrol işlevlerini sunar."""
import json
import math
import re
import time
from pathlib import Path

import joblib

from ml.features import decode, handcrafted
from ml.rules import find_rules

MODELS = Path(__file__).resolve().parent.parent / "models"
ESIK = 0.5
SEVIYELER = ["Güvenli", "Düşük", "Orta", "Yüksek", "Kritik"]
ONERI = {
    "Güvenli": "Şüpheli bir unsur bulunmadı. Yine de sorgular parametreli çalıştırılmalıdır.",
    "Düşük": "Zayıf belirtiler var. Girdiyi kaydedip izlemek yeterlidir.",
    "Orta": "Girdi engellenmeli ve kaynağı izlenmelidir.",
    "Yüksek": "Girdi engellenmeli; veri sızdırma ihtimaline karşı veritabanı kayıtları incelenmelidir.",
    "Kritik": "Girdi derhal engellenmeli, kaynak adres kısıtlanmalı ve veritabanı yetkileri gözden geçirilmelidir.",
}
_TOKEN = re.compile(r"[A-Za-z_@$][\w@$.]*|\d+|--|\|\||&&|/\*.*?\*/|[^\w\s]", re.S)


class Detector:
    def __init__(self):
        self.meta = json.loads((MODELS / "metrikler.json").read_text(encoding="utf-8"))
        self.hafif = json.loads((MODELS / "hafif_model.json").read_text(encoding="utf-8"))
        self.modeller = {k: joblib.load(MODELS / f"{k}.joblib") for k in self.meta["modeller"]}
        self.en_iyi = self.meta["en_iyi"]
        self.olasilik(["ısınma"])  # ilk istek yavaş olmasın

    def olasilik(self, metinler: list[str], model: str | None = None) -> list[float]:
        return self.modeller[model or self.en_iyi].predict_proba(metinler)[:, 1].tolist()

    # ---------- yazarken kontrol ----------
    def hizli(self, sorgu: str) -> dict:
        t = time.perf_counter()
        h = self.hafif
        x = handcrafted(sorgu)
        z = h["sabit"] + sum((v - o) / s * w for v, o, s, w in
                             zip(x, h["ortalama"], h["olcek"], h["agirlik"]))
        p = 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))
        kurallar = [r for r in find_rules(decode(sorgu)) if r["agirlik"] > 1]
        en_agir = max((r["agirlik"] for r in kurallar), default=0)
        if not sorgu.strip():
            durum, p = "bos", 0.0
        elif p >= ESIK and kurallar:
            durum = "tehlike"
        elif p >= ESIK or en_agir >= 3:
            durum = "supheli"
        else:
            durum = "guvenli"
        ipuclari = list(dict.fromkeys(r["baslik"] for r in kurallar))[:3]
        return {"durum": durum, "olasilik": round(p, 4), "ipuclari": ipuclari,
                "sure_ms": round((time.perf_counter() - t) * 1000, 3)}

    # ---------- tam analiz ----------
    def analiz(self, sorgu: str) -> dict:
        t = time.perf_counter()
        cozulmus = decode(sorgu)
        p = self.olasilik([sorgu])[0]
        bulgular = find_rules(cozulmus)
        # Kararı model verir. Güvenlik ağı: yığılmış/yıkıcı sorgu veya işletim sistemi
        # komutu (ağırlık 4) bulunursa model kaçırsa bile girdi saldırı sayılır.
        kural_karari = p < ESIK and any(b["agirlik"] >= 4 for b in bulgular)
        saldiri = p >= ESIK or kural_karari
        seviye, puan = self._seviye(p, saldiri, bulgular)
        etkiler = self._etkiler(cozulmus, p)
        for b in bulgular:  # bulgunun içindeki sözcüklerin modele toplam etkisi
            b["etki"] = round(sum(e["etki"] for e in etkiler
                                  if e["bas"] >= b["bas"] and e["son"] <= b["son"] and e["etki"] > 0), 4)
        oylar = [{"model": k, "ad": m["ad"], "olasilik": round(self.olasilik([sorgu], k)[0], 4)}
                 for k, m in self.meta["modeller"].items()]
        uyari = None
        if kural_karari:
            uyari = (f"Model saldırı olasılığını %{p * 100:.0f} buldu ve girdiyi normal saydı. "
                     "Karar, kritik komut kalıbı nedeniyle güvenlik ağı kuralından geldi.")
        elif not saldiri and any(b["agirlik"] >= 3 for b in bulgular):
            uyari = "Model girdiyi normal buldu, ancak kural motoru güçlü bir saldırı kalıbı gördü. Elle inceleyin."
        elif saldiri and not bulgular:
            uyari = "Model saldırı dedi, ancak bilinen bir kalıp eşleşmedi. Yanlış alarm olabilir; elle inceleyin."
        return {
            "sorgu": sorgu, "cozulmus": cozulmus, "kodlanmis": cozulmus != sorgu,
            "saldiri": saldiri, "karar_kaynagi": "kural" if kural_karari else "model", "olasilik": round(p, 4),
            "guven": round(p if saldiri else 1 - p, 4),
            "seviye": seviye, "risk_puani": puan, "oneri": ONERI[seviye], "uyari": uyari,
            "bulgular": bulgular, "etkiler": etkiler, "oylar": oylar,
            "model": self.meta["modeller"][self.en_iyi]["ad"],
            "sure_ms": round((time.perf_counter() - t) * 1000, 2),
        }

    @staticmethod
    def _seviye(p: float, saldiri: bool, bulgular: list[dict]) -> tuple[str, int]:
        """Olasılık 'ne kadar eminiz', kural ağırlığı 'başarılı olursa ne kadar zarar verir'."""
        agir = max((b["agirlik"] for b in bulgular), default=0)
        cesit = len({b["kategori"] for b in bulgular})
        if not saldiri:
            sev = "Düşük" if agir >= 2 or p >= 0.25 else "Güvenli"
            return sev, round(min(39, 30 * p + 6 * agir)) if sev == "Düşük" else round(min(15, 30 * p))
        puan = round(min(100, 35 * p + 13 * agir + 3 * min(cesit, 4)))
        if agir >= 4:
            return "Kritik", max(puan, 85)
        if agir == 3:
            return "Yüksek", max(65, min(puan, 84))
        return "Orta", max(40, min(puan, 64))

    def _etkiler(self, metin: str, p0: float) -> list[dict]:
        """Örtme (occlusion): her parça çıkarılıp olasılıktaki değişim ölçülür."""
        parcalar = list(_TOKEN.finditer(metin))[:60]
        if not parcalar:
            return []
        varyant = [metin[: m.start()] + " " + metin[m.end():] for m in parcalar]
        return [{"metin": m.group(0), "bas": m.start(), "son": m.end(), "etki": round(p0 - p, 4)}
                for m, p in zip(parcalar, self.olasilik(varyant))]
