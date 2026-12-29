# Makine Öğrenmesiyle SQL Injection Tespiti

Bir web uygulamasına gelen girdinin SQL Injection içerip içermediğini tahmin eden uçtan uca sistem: veri analizi, beş modelin karşılaştırılması, FastAPI servisi ve dört ekranlı web arayüzü.

**Hazırlayan:** Ferhat İldeniz – 02240224135

![Girdi ekranı](docs/ekranlar/03_girdi_tehlike.png)

## Kurulum (Windows)

Gereken: Python 3.12 veya üstü ([python.org](https://www.python.org/downloads/), kurulumda **Add to PATH** işaretli).

1. Depoyu indirin (**Code → Download ZIP**) ve klasöre çıkarın.
2. `1_KURULUM.bat` dosyasına çift tıklayın (bir kez yeterli).
3. `2_BASLAT.bat` dosyasına çift tıklayın. Tarayıcı `http://127.0.0.1:8000` adresini açar.

Eğitilmiş modeller depoda hazırdır; yeniden eğitmek zorunlu değildir.

## Kurulum (Linux / macOS)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.main:app --port 8000
```

### Sorun giderme

| Belirti | Çözüm |
|---|---|
| `WinError 10048` | 8000 portu dolu. Açık kalan sunucu penceresini kapatıp `2_BASLAT.bat` dosyasını yeniden çalıştırın. |
| Tarayıcı kendiliğinden açılmıyor | Adres çubuğuna `http://127.0.0.1:8000` yazın. |
| `python` bulunamadı | Python 3.12 veya üstünü kurarken "Add python.exe to PATH" kutusunu işaretleyin. |

## Klasörler

| Yol | İçerik |
|---|---|
| `notebooks/` | `01_veri_analizi.ipynb`, `02_model_gelistirme.ipynb` (çıktılarıyla birlikte) |
| `ml/` | Normalleştirme, özellikler, kurallar, eğitim kodu |
| `backend/` | FastAPI servisi, tespit mantığı, SQLite geçmişi |
| `frontend/` | HTML, CSS, JavaScript arayüz (harici kütüphane yok) |
| `models/` | Eğitilmiş modeller ve `metrikler.json` |
| `data/` | Ham veri seti ve elle yazılmış saha testi |
| `tests/` | Otomatik testler |
| `docs/` | Rapor, ekran görüntüleri, grafikler |

## API

| Yöntem | Adres | Görev |
|---|---|---|
| POST | `/api/analiz` | Tam analiz: saldırı var/yok, güven, tehlike seviyesi, şüpheli unsurlar |
| POST | `/api/hizli-kontrol` | Yazarken hafif ön kontrol (kayıt tutmaz) |
| GET | `/api/gecmis` | Listeleme; `arama`, `sonuc`, `seviye`, `sayfa` parametreleri |
| DELETE | `/api/gecmis` | Geçmişi tamamen temizler |
| DELETE | `/api/gecmis/{id}` | Tek kaydı siler |
| GET | `/api/gecmis/csv` | Geçmişi CSV olarak indirir |
| GET | `/api/modeller` | Bütün modellerin performans metrikleri |

Etkileşimli belge: `http://127.0.0.1:8000/docs`

## Diğer komutlar

```bash
python -m ml.train          # modelleri yeniden eğit   (Windows: 3_MODEL_EGIT.bat)
python -m pytest -q         # testler                  (Windows: 4_TESTLER.bat)
```

Notebook'ları açmak için: `pip install -r requirements-dev.txt`, ardından `jupyter notebook`.

## Veri seti

SQLiV3 (Syed Saqlain Hussain, [Kaggle](https://www.kaggle.com/datasets/syedsaqlainhussain/sql-injection-dataset)) ve WAF-A-MoLE ile gizlenmiş saldırılar içeren SQLiV5 ([nidnogg/sqliv5-dataset](https://github.com/nidnogg/sqliv5-dataset), MIT lisansı: `data/raw/LICENSE-sqliv5-dataset.txt`).

## Sınırlar

Bu proje eğitim amaçlıdır. Tespit sistemi, **parametreli sorguların yerine geçmez**; ek bir savunma katmanıdır. Girilen sorgular hiçbir veritabanında çalıştırılmaz. Servisin kimlik doğrulaması yoktur; varsayılan olarak yalnızca kendi bilgisayarınızdan erişilir.
