"""Şüpheli SQL unsurlarını metin içindeki konumlarıyla bulan kural motoru.

Kurallar kararı vermez; kararı makine öğrenmesi modeli verir. Kurallar
(1) modele yapısal özellik sağlar, (2) kullanıcıya "neden" sorusunun
cevabını gösterir, (3) tehlike seviyesini belirlemede kullanılır.
"""
import re

# Kelimeler arasında boşluk veya /* */ yorumu olabilir (filtre atlatma tekniği)
S = r"(?:\s|/\*.*?\*/)*"
S1 = r"(?:\s|/\*.*?\*/|\()+"

# (kategori, başlık, açıklama, ağırlık 1-4, desen)
_RULES = [
    ("sistem", "İşletim sistemi / dosya erişimi",
     "Veritabanı üzerinden komut çalıştırma veya dosya okuma-yazma girişimi.", 4,
     r"\bxp_\w+|\bsp_(?:oacreate|configure|executesql)\b|\binto" + S1 + r"(?:out|dump)file\b"
     r"|\bload_file" + S + r"\(|\bload" + S1 + r"data\b|\bsys_(?:exec|eval)\b|\bopenrowset\b"
     r"|\bto" + S1 + r"program\b|\butl_(?:file|http)\b"),
    ("yigin", "Yığılmış (stacked) sorgu",
     "Noktalı virgülden sonra ikinci bir SQL komutu başlatılıyor.", 4,
     r";" + S + r"(?:drop|delete|insert|update|exec(?:ute)?|shutdown|create|alter|truncate|"
     r"select|declare|grant|if|begin|waitfor|copy|call)\b"),
    ("yikici", "Yıkıcı komut",
     "Tablo veya veritabanı silen/boşaltan komut.", 4,
     r"\bdrop" + S1 + r"(?:table|database|user|schema|view|column)\b|\btruncate" + S1 + r"table\b|\bshutdown\b(?=" + S + r"(?:$|;|--|with))"),
    ("union", "UNION tabanlı veri çekme",
     "Başka bir tablonun verisini sonuca eklemeye çalışır.", 3,
     r"\bunion" + S1 + r"(?:all|distinct)?(?:\s|/\*.*?\*/|\()*select\b"),
    ("zaman", "Zaman tabanlı kör enjeksiyon",
     "Yanıtı bilerek geciktirerek bilgi sızdırmaya çalışır.", 3,
     r"\b(?:pg_)?sleep" + S + r"\(|\bbenchmark" + S + r"\(|\bwaitfor" + S1 + r"(?:delay|time)\b"
     r"|\bdbms_(?:pipe\.receive_message|lock\.sleep)\b|\brandomblob" + S + r"\("
     r"|\bregexp_substring" + S + r"\(" + S + r"repeat"),
    ("hata", "Hata tabanlı bilgi sızdırma",
     "Hata iletisinin içine veri yerleştirmeye çalışır.", 3,
     r"\bextractvalue" + S + r"\(|\bupdatexml" + S + r"\(|\butl_inaddr\b|\bctxsys\b|\bxmltype" + S + r"\("
     r"|\bprocedure" + S1 + r"analyse\b|\bfloor" + S + r"\(" + S + r"rand\b|\bconvert" + S + r"\(" + S + r"int\b|\b1/0\b"),
    ("sema", "Şema / sürüm keşfi",
     "Tablo adlarını, kullanıcıyı veya sürüm bilgisini öğrenmeye çalışır.", 3,
     r"\binformation_schema\b|\bsqlite_master\b|\bpg_(?:catalog|user|shadow)\b|\bsysobjects\b|\bsyscolumns\b"
     r"|\bsysibm\b|\bsys\.\w+|\ball_(?:tables|users|tab_columns)\b|\brdb\$\w+|\bdomain\.\w+"
     r"|\bmysql\.user\b|\bsysusers\b|@@\w+|\b(?:version|database|current_user|system_user|user)" + S + r"\(" + S + r"\)"),
    ("totoloji", "Her zaman doğru koşul (totoloji)",
     "WHERE koşulunu etkisiz bırakır; giriş ekranını atlatmada kullanılır.", 3,
     r"\b(?:or|\|\|)" + S1 + r"(?:not" + S1 + r")?(['\"]?)(\w+)\1" + S + r"(?:=|like|<=>)" + S + r"\(?['\"]?\2\b['\"]?"
     r"|\bor" + S1 + r"(?:true|1)\b(?!" + S + r"[=<>\w])"
     r"|\bor" + S1 + r"['\"]?(\w+)['\"]?" + S + r"(?:<|>|!=|<>|>=|<=)" + S + r"['\"]?\d+['\"]?"
     r"|['\"]" + S + r"or" + S + r"['\"]" ),
    ("kosul", "Koşullu / boolean kör deneme",
     "Doğru ve yanlış koşullara verilen yanıt farkından bilgi çıkarmaya çalışır.", 2,
     r"\band" + S1 + r"['\"]?(\w+)['\"]?" + S + r"(?:=|like|rlike)" + S + r"\(?['\"]?(?:\1\b|\d+\b)['\"]?(?=" + S + r"(?:$|--|#|\)|and|or|;))"
     r"|\bor" + S1 + r"['\"]?\d+['\"]?" + S + r"=" + S + r"['\"]?\d+['\"]?|\bwhere" + S1 + r"(\d+)" + S + r"=" + S + r"\2\b"
     r"|\bcase" + S1 + r"when\b|\biif" + S + r"\(|\belt" + S + r"\(|\bmake_set" + S + r"\(|\brlike\b"
     r"|\b(?:ascii|substr(?:ing)?)" + S + r"\(" + S + r"(?:\(|select|substr)"),
    ("order_by", "Sütun sayısı denemesi",
     "UNION öncesinde tablodaki sütun sayısını bulmak için kullanılır.", 2,
     r"\b(?:order|group)" + S1 + r"by" + S1 + r"\d+(?=" + S + r"(?:--|#|$))"),
    ("kodlama", "Karakter kodlama ile gizleme",
     "Metin CHAR/CHR/onaltılık kodla yazılarak filtreler atlatılmaya çalışılır.", 2,
     r"\bcha?r" + S + r"\(" + S + r"(?:\d+|0x[0-9a-f]+)[\d\s,]*\)|\b0x[0-9a-f]{4,}\b|/\*!\d*"),
    ("alt_sorgu", "Alt sorgu enjeksiyonu",
     "Tırnak veya işleçten sonra parantez içinde yeni bir SELECT açılıyor.", 2,
     r"(?:['\"]" + S + r"(?:\+|\|\|)|=|,|\band|\bor)" + S + r"\(" + S + r"select\b(?=.*(?:--|#|['\"]|=))"),
    ("kacis", "Tırnaktan kaçış",
     "Metin alanı kapatılıp devamına SQL yazılıyor.", 2,
     r"\d" + S + r"%?\)" + r"(?:\s|\))*(?:(?:as\s+\w+\s+)?(?:where|and|or|union|order|having)\b|--|#|;)"
     r"|['\"]" + S + r"%?\)*" + S + r"(?:(?:or|and|union|having|where|order|group|like|as|rlike)\b(?=\s*[\s'\"(\d]).*?(?==|\bselect\b|\bby\b|\blike\b|['\"]|\d)|\|\||;|\+" + S + r"\(|--|#)"),
    ("yorum", "SQL yorum işareti",
     "Sorgunun kalan kısmını (ör. parola denetimini) devre dışı bırakır.", 1,
     r"--(?=\s|$|\+|-|\w{0,6}$)|(?<=[\w'\")\s])#(?=\s*\w{0,6}\s*$)|/\*"),
]

RULES = [(k, b, a, w, re.compile(d, re.I | re.S)) for k, b, a, w, d in _RULES]

MAX_LEN = 5000
_STATEMENT = re.compile(r"\s*(?:select|insert|update|delete|create|alter|with)\b", re.I)


def find_rules(text: str) -> list[dict]:
    """Her kural eşleşmesini konumuyla döndürür (en çok 40 bulgu)."""
    text = text[:MAX_LEN]
    out = []
    # Tırnakları dengeli, baştan sona tam bir SQL ifadesinde "tırnaktan kaçış" yoktur
    tam_ifade = bool(_STATEMENT.match(text)) and text.count("'") % 2 == 0 and text.count('"') % 2 == 0
    for kat, baslik, acik, agirlik, desen in RULES:
        if kat == "kacis" and tam_ifade:
            continue
        for i, m in enumerate(desen.finditer(text)):
            if m.end() == m.start():
                continue
            out.append({
                "kategori": kat, "baslik": baslik, "aciklama": acik, "agirlik": agirlik,
                "bas": m.start(), "son": m.end(), "metin": m.group(0),
            })
            if i >= 4:
                break
    out.sort(key=lambda r: (-r["agirlik"], r["bas"]))
    return out[:40]
