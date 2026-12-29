"""Beş algoritmayı karşılaştırır, en iyisini seçip kaydeder.

Kullanım:  python -m ml.train
"""
import json
import platform
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedGroupKFold, cross_validate
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.preprocessing import MaxAbsScaler, StandardScaler
from sklearn.svm import LinearSVC

from . import dataset
from .features import FEATURE_NAMES, HandcraftedFeatures, decode, normalize
from .rules import find_rules

MODELS = dataset.ROOT / "models"
SEED = dataset.SEED


def ozellikler():
    """Karakter 1-4 gram TF-IDF (normalleştirilmiş metin) + 28 yapısal özellik."""
    return FeatureUnion([
        ("ngram", TfidfVectorizer(analyzer="char", ngram_range=(1, 4), preprocessor=normalize,
                                  max_features=20000, sublinear_tf=True)),
        ("yapisal", make_pipeline(HandcraftedFeatures(), MaxAbsScaler())),
    ])


def adaylar() -> dict:
    return {
        "naive_bayes": ("Multinomial Naive Bayes",
                        make_pipeline(ozellikler(), MultinomialNB(alpha=0.1))),
        "lojistik_regresyon": ("Lojistik Regresyon",
                               make_pipeline(ozellikler(), LogisticRegression(alpha=0.1, max_iter=2000))),
        "dogrusal_svm": ("Doğrusal SVM (kalibre)",
                         make_pipeline(ozellikler(), CalibratedClassifierCV(
                             LinearSVC(C=1.0, random_state=SEED), cv=3))),
        "rastgele_orman": ("Rastgele Orman",
                           make_pipeline(ozellikler(), RandomForestClassifier(
                               n_estimators=120, min_samples_leaf=2, random_state=SEED, n_jobs=1))),
        "gradyan_artirma": ("Gradyan Artırma (yalnız yapısal)",
                            make_pipeline(HandcraftedFeatures(), HistGradientBoostingClassifier(
                                max_iter=200, learning_rate=0.1, random_state=SEED))),
    }


def ham_referans():
    """Normalleştirme yapılmazsa ne olur? Karşılaştırma amaçlı, aday değildir."""
    return make_pipeline(TfidfVectorizer(analyzer="char", ngram_range=(1, 4), lowercase=False,
                                         max_features=20000),
                         LogisticRegression(alpha=0.1, max_iter=2000))


def bol(df: pd.DataFrame):
    """%80 eğitim / %20 test. Aynı şablon iki tarafa birden düşmez."""
    kf = StratifiedGroupKFold(5, shuffle=True, random_state=SEED)
    tr, te = next(kf.split(df, df["etiket"], df["sablon"]))
    return df.iloc[tr].reset_index(drop=True), df.iloc[te].reset_index(drop=True)


def bicim_degistir(te: pd.DataFrame) -> pd.Series:
    """Saldırıları BÜYÜK, normalleri küçük harfe çevirir (kısayol testi)."""
    return pd.Series([q.upper() if y else q.lower() for q, y in zip(te["sorgu"], te["etiket"])])


def capraz_dogrula(model, tr, n_jobs=-1) -> dict:
    kf = StratifiedGroupKFold(5, shuffle=True, random_state=SEED + 1)
    r = cross_validate(model, tr["sorgu"], tr["etiket"], groups=tr["sablon"], cv=kf, n_jobs=n_jobs,
                       scoring=("f1", "recall", "precision"))
    return {"cv_f1_ort": r["test_f1"].mean(), "cv_f1_std": r["test_f1"].std(),
            "cv_recall_ort": r["test_recall"].mean(), "cv_precision_ort": r["test_precision"].mean()}


def olc(y, p, esik=0.5) -> dict:
    t = (p >= esik).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, t, labels=[0, 1]).ravel()
    return {"dogruluk": accuracy_score(y, t), "kesinlik": precision_score(y, t),
            "duyarlilik": recall_score(y, t), "f1": f1_score(y, t),
            "yanlis_alarm": fp / (fp + tn), "roc_auc": roc_auc_score(y, p),
            "pr_auc": average_precision_score(y, p),
            "karisiklik": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}}


def degerlendir(model, te, adv_test, saha) -> dict:
    p = model.predict_proba(te["sorgu"])[:, 1]
    m = olc(te["etiket"], p)
    m["bicim_f1"] = f1_score(te["etiket"], model.predict(bicim_degistir(te)))
    m["gizli_duyarlilik"] = float(model.predict(adv_test).mean())
    ps = model.predict_proba(saha["sorgu"])[:, 1]
    m["saha"] = olc(saha["etiket"], ps)
    fpr, tpr, _ = roc_curve(te["etiket"], p)
    grid = np.unique(np.concatenate([np.linspace(0, 0.05, 40), np.linspace(0.05, 1, 20)]))
    m["roc"] = [[round(float(x), 5), round(float(np.interp(x, fpr, tpr)), 5)] for x in grid]
    sure = []
    for q in te["sorgu"].sample(120, random_state=SEED):
        t = time.perf_counter()
        model.predict_proba([q])
        sure.append((time.perf_counter() - t) * 1000)
    m["tahmin_ms"] = float(np.median(sure))
    return m


def hafif_model(tr) -> dict:
    """Yazarken kontrol için: yapısal özellikler + lojistik regresyon (JSON)."""
    sc = StandardScaler()
    X = sc.fit_transform(HandcraftedFeatures().transform(tr["sorgu"]))
    lr = LogisticRegression(alpha=1.0, max_iter=2000).fit(X, tr["etiket"])
    return {"ozellikler": FEATURE_NAMES, "ortalama": sc.mean_.tolist(), "olcek": sc.scale_.tolist(),
            "agirlik": lr.coef_[0].tolist(), "sabit": float(lr.intercept_[0])}


def hafif_olasilik(hm: dict, metinler) -> np.ndarray:
    X = HandcraftedFeatures().transform(metinler)
    z = (X - np.array(hm["ortalama"])) / np.array(hm["olcek"]) @ np.array(hm["agirlik"]) + hm["sabit"]
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


def sec(sonuc: dict) -> str:
    """Seçim yalnız eğitim/doğrulama ölçümleriyle yapılır, test kümesine bakılmaz.

    Puan = (çapraz doğrulama F1 + gizlenmiş doğrulama duyarlılığı) / 2
    """
    return max(sonuc, key=lambda k: sonuc[k]["secim_puani"])


def tr_sayi(x, basamak):
    return f"{x:.{basamak}f}".replace(".", ",")


def yuvarla(o):
    if isinstance(o, dict):
        return {k: yuvarla(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [yuvarla(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return round(float(o), 5)
    return o


def main():
    MODELS.mkdir(exist_ok=True)
    df, _ = dataset.clean(dataset.load_raw())
    tr, te = bol(df)
    adv = dataset.load_adversarial().sample(frac=1, random_state=SEED).reset_index(drop=True)
    adv_val, adv_test = adv[: len(adv) // 2], adv[len(adv) // 2:]
    saha = dataset.load_field()
    print(f"eğitim={len(tr)} test={len(te)} gizlenmiş doğrulama/test={len(adv_val)}/{len(adv_test)} saha={len(saha)}")

    sonuc = {}
    for k, (ad, model) in adaylar().items():
        t = time.perf_counter()
        cv = capraz_dogrula(model, tr)
        t1 = time.perf_counter()
        model.fit(tr["sorgu"], tr["etiket"])
        egitim = time.perf_counter() - t1
        m = {"ad": ad, **cv, "egitim_sn": egitim, "gizli_dogrulama": float(model.predict(adv_val).mean())}
        m["secim_puani"] = (m["cv_f1_ort"] + m["gizli_dogrulama"]) / 2
        m.update(degerlendir(model, te, adv_test, saha))
        yol = MODELS / f"{k}.joblib"
        joblib.dump(model, yol, compress=3)
        m["boyut_mb"] = yol.stat().st_size / 1e6
        sonuc[k] = m
        print(f"{ad:34} CV-F1={m['cv_f1_ort']:.4f} test-F1={m['f1']:.4f} gizli={m['gizli_duyarlilik']:.4f} "
              f"saha={m['saha']['dogruluk']:.3f} {m['tahmin_ms']:.1f}ms {m['boyut_mb']:.1f}MB "
              f"({time.perf_counter() - t:.0f}s)", flush=True)

    ham = ham_referans().fit(tr["sorgu"], tr["etiket"])
    ref = {"ham_metin": {"ad": "Normalleştirmesiz (ham metin) LR", **degerlendir(ham, te, adv_test, saha)}}
    hm = hafif_model(tr)
    (MODELS / "hafif_model.json").write_text(json.dumps(hm, ensure_ascii=False, indent=1), encoding="utf-8")
    ref["hafif"] = {"ad": "Hafif model (yazarken kontrol)", **olc(te["etiket"], hafif_olasilik(hm, te["sorgu"])),
                    "gizli_duyarlilik": float((hafif_olasilik(hm, adv_test) >= .5).mean()),
                    "saha": olc(saha["etiket"], hafif_olasilik(hm, saha["sorgu"]))}
    kural = lambda s: np.array([float(any(r["agirlik"] > 1 for r in find_rules(decode(q)))) for q in s])
    ref["kural"] = {"ad": "Yalnız kural motoru", **olc(te["etiket"], kural(te["sorgu"])),
                    "gizli_duyarlilik": float(kural(adv_test).mean()), "saha": olc(saha["etiket"], kural(saha["sorgu"]))}

    en_iyi = sec(sonuc)
    b = sonuc[en_iyi]
    # Canlı sistem: en iyi model VEYA ağırlığı 4 olan (kritik) kural
    son = joblib.load(MODELS / f"{en_iyi}.joblib")
    kritik = lambda s: np.array([float(any(r["agirlik"] == 4 for r in find_rules(decode(q)))) for q in s])
    birlesik = lambda s: np.maximum(son.predict_proba(s)[:, 1], kritik(s))
    ref["sistem"] = {"ad": "Canlı sistem (model + güvenlik ağı)", **olc(te["etiket"], birlesik(te["sorgu"])),
                     "gizli_duyarlilik": float((birlesik(adv_test) >= .5).mean()),
                     "saha": olc(saha["etiket"], birlesik(saha["sorgu"]))}
    ikinci = sorted(sonuc.values(), key=lambda m: -m["secim_puani"])[1]
    meta = {
        "en_iyi": en_iyi,
        "secim_olcutu": "Seçim puanı = (5 katlı çapraz doğrulama F1 + gizlenmiş saldırı doğrulama duyarlılığı) / 2",
        "secim_nedeni": (
            f"{b['ad']}, {tr_sayi(b['secim_puani'], 3)} seçim puanıyla ilk sırada "
            f"({ikinci['ad']}: {tr_sayi(ikinci['secim_puani'], 3)}). Çapraz doğrulamada F1 değeri "
            f"{tr_sayi(b['cv_f1_ort'], 3)}; biçimi bozularak gizlenmiş doğrulama saldırılarının "
            f"%{tr_sayi(b['gizli_dogrulama'] * 100, 1)} kadarını yakaladı. Seçim test kümesine bakılmadan yapıldı."),
        "modeller": sonuc, "referanslar": ref,
        "veri": {"temiz": len(df), "egitim": len(tr), "test": len(te), "gizli_dogrulama": len(adv_val),
                 "gizli_test": len(adv_test), "saha": len(saha),
                 "saldiri": int(df["etiket"].sum()), "normal": int((df["etiket"] == 0).sum())},
        "ortam": {"python": platform.python_version(), "sklearn": sklearn.__version__,
                  "sistem": f"{platform.system()} {platform.release()}",
                  "tarih": datetime.now(timezone.utc).isoformat(timespec="seconds")},
    }
    (MODELS / "metrikler.json").write_text(json.dumps(yuvarla(meta), ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nEN İYİ MODEL:", b["ad"], "\n", meta["secim_nedeni"])


if __name__ == "__main__":
    main()
