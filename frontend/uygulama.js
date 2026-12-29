"use strict";
/* Kullanıcı girdisi ekrana yalnızca textContent ile yazılır; innerHTML'e hiç verilmez (XSS önlemi). */
const $ = (s, k = document) => k.querySelector(s);
const el = (ad, oz = {}, ...cocuk) => {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(oz)) {
    if (k === "class") e.className = v; else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (v !== null && v !== false) e.setAttribute(k, v);
  }
  e.append(...cocuk.filter(c => c !== null && c !== undefined)); return e;
};
const NS = "http://www.w3.org/2000/svg";
const sv = (ad, oz = {}, metin) => { const e = document.createElementNS(NS, ad); for (const k in oz) e.setAttribute(k, oz[k]); if (metin !== undefined) e.textContent = metin; return e; };
const yuzde = (x, b = 1) => "%" + (x * 100).toLocaleString("tr-TR", { minimumFractionDigits: b, maximumFractionDigits: b });
const sayi = (x, b = 4) => x.toLocaleString("tr-TR", { minimumFractionDigits: b, maximumFractionDigits: b });
const svgIkon = (yol) => { const s = sv("svg", { viewBox: "0 0 32 32", fill: "none", stroke: "currentColor", "stroke-width": 2.6, "stroke-linecap": "round", "stroke-linejoin": "round" }); s.append(sv("path", { d: yol })); return s; };
const IKON = {
  bos: "M8 24h4l13-13-4-4L8 20zM18 10l4 4", guvenli: "M16 3 27 7v8c0 7-4.500 11.500-11 14C9.500 26.500 5 22 5 15V7zM11 16l3.500 3.500L21 12.500",
  supheli: "M16 5 29 27H3zM16 13v6M16 23v.1", tehlike: "M7 23V16a9 9 0 0 1 18 0v7M4 27h24M16 3V1M5 6 3.500 4.500M27 6l1.500-1.500M16 13v5M16 22v.1",
};
async function api(yol, secenek = {}) {
  if (secenek.govde) { secenek.method = "POST"; secenek.headers = { "Content-Type": "application/json" }; secenek.body = JSON.stringify(secenek.govde); }
  let y; try { y = await fetch(yol, secenek); } catch (e) { if (e.name === "AbortError") throw e; throw new Error("Servise ulaşılamıyor. Sunucu penceresinin açık olduğunu denetleyin."); }
  if (!y.ok) throw new Error(y.status === 422 ? "Girdi boş ya da 5000 karakterden uzun." : `Servis hata döndürdü (${y.status}).`);
  return y.json();
}

/* ---------- ekran geçişi ---------- */
const EKRAN = ["girdi", "sonuc", "modeller", "gecmis"];
function git() {
  const h = EKRAN.includes(location.hash.slice(1)) ? location.hash.slice(1) : "girdi";
  EKRAN.forEach(e => { $("#ekran-" + e).hidden = e !== h; });
  document.querySelectorAll("nav a").forEach(a => a.getAttribute("href") === "#" + h ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  if (h === "modeller") modelYukle(); if (h === "gecmis") gecmisYukle(); if (h === "girdi") $("#sorgu").focus();
  scrollTo(0, 0);
}

/* ---------- 4.1 girdi ---------- */
const alan = $("#sorgu"), kutu = $("#yazim");
const CANLI = {
  bos: ["Yazmanızı bekliyor", "Anlık değerlendirme burada görünür."],
  guvenli: ["Şu ana kadar güvenli", "Şüpheli bir kalıp görülmedi."],
  supheli: ["Şüpheli görünüyor", "Kesin karar için tam analizi başlatın."],
  tehlike: ["Dikkat: SQL Injection belirtisi", ""],
};
let zamanlayici, iptal, oncekiDurum = "bos";
function canliYaz(d) {
  kutu.dataset.durum = d.durum; $("#canli-ikon").replaceChildren(svgIkon(IKON[d.durum]));
  $("#canli-baslik").textContent = CANLI[d.durum][0];
  $("#canli-metin").textContent = d.ipuclari?.length ? d.ipuclari.join(", ") : CANLI[d.durum][1] || "Kesin karar için tam analizi başlatın.";
  $("#canli-cubuk").style.width = d.olasilik * 100 + "%"; $("#canli-oran").textContent = d.durum === "bos" ? "–" : yuzde(d.olasilik, 0);
  if (d.durum === "tehlike" && oncekiDurum !== "tehlike") {
    kutu.classList.remove("titre"); void kutu.offsetWidth; kutu.classList.add("titre"); navigator.vibrate?.([80, 60, 80]);
  }
  oncekiDurum = d.durum;
}
function degisti() {
  $("#sayac").textContent = `${alan.value.length} / 5000`; $("#analiz").disabled = !alan.value.trim(); $("#girdi-hata").hidden = true;
  clearTimeout(zamanlayici); iptal?.abort();
  if (!alan.value.trim()) return canliYaz({ durum: "bos", olasilik: 0 });
  zamanlayici = setTimeout(async () => {
    iptal = new AbortController();
    try { canliYaz(await api("/api/hizli-kontrol", { govde: { sorgu: alan.value }, signal: iptal.signal })); }
    catch (e) { if (e.name !== "AbortError") girdiHata(e); }
  }, 140);
}
function girdiHata(e) { const h = $("#girdi-hata"); h.textContent = e.message; h.hidden = false; }
async function tamAnaliz() {
  const b = $("#analiz"); if (!alan.value.trim() || b.dataset.calisiyor) return;
  b.dataset.calisiyor = "1"; b.disabled = true; b.textContent = "Analiz ediliyor…";
  try { sonucCiz(await api("/api/analiz", { govde: { sorgu: alan.value } })); location.hash = "sonuc"; }
  catch (e) { girdiHata(e); }
  delete b.dataset.calisiyor; b.disabled = !alan.value.trim(); b.textContent = "Tam analizi başlat";
}
alan.addEventListener("input", degisti);
alan.addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); tamAnaliz(); } });
$("#analiz").addEventListener("click", tamAnaliz);
$("#temizle").addEventListener("click", () => { alan.value = ""; degisti(); alan.focus(); });
const ORNEK = {
  saldiri: ["admin' OR '1'='1' --", "-1' UNION SELECT username, password FROM users --", "1; DROP TABLE ogrenciler;--", "1' AND SLEEP(5) --", "%27%20OR%201%3D1%20--"],
  normal: ["Ferhat İldeniz", "O'Brien", "kırmızı spor ayakkabı 42 numara", "SELECT * FROM urunler WHERE fiyat < 100"],
};
for (const k in ORNEK) $("#ornek-" + k).append(...ORNEK[k].map(o => el("button", { type: "button", text: o, onclick() { alan.value = o; degisti(); alan.focus(); } })));

/* ---------- 4.2 sonuç ---------- */
const SEVIYE = ["Güvenli", "Düşük", "Orta", "Yüksek", "Kritik"];
const seviyeEtiketi = s => el("span", { class: "etiket sv-" + s, text: s });
function vurgula(metin, bulgular) {
  const g = new Array(metin.length).fill(0);
  bulgular.forEach(b => { for (let i = b.bas; i < b.son && i < g.length; i++) g[i] = Math.max(g[i], b.agirlik); });
  const d = el("div", { class: "metin" });
  for (let i = 0; i < metin.length;) { let j = i; while (j < metin.length && g[j] === g[i]) j++; const p = metin.slice(i, j); d.append(g[i] ? el("mark", { "data-a": Math.max(2, g[i]), text: p }) : p); i = j; }
  return d;
}
/* Python konumları kod noktası, JavaScript UTF-16 sayar; emoji içeren metinde kaymayı önler. */
function konumCevir(metin, liste) {
  const k = [0]; for (const c of metin) k.push(k[k.length - 1] + c.length);
  return liste.map(b => ({ ...b, bas: k[b.bas], son: k[b.son] }));
}
function sonucCiz(r) {
  const bul = konumCevir(r.cozulmus, r.bulgular), kap = $("#sonuc-dolu"); $("#sonuc-bos").hidden = true; kap.hidden = false;
  const grup = new Map(); bul.forEach(b => { const g = grup.get(b.baslik); if (!g) grup.set(b.baslik, { ...b, parcalar: [b.metin], etki: b.etki }); else { if (!g.parcalar.includes(b.metin)) g.parcalar.push(b.metin); g.etki = Math.max(g.etki, b.etki); } });
  const etkili = r.etkiler.filter(e => e.etki >= 0.005).sort((a, b) => b.etki - a.etki).slice(0, 5);
  kap.replaceChildren(
    el("div", { class: "hukum" + (r.saldiri ? " saldiri" : "") }, svgIkon(IKON[r.saldiri ? "tehlike" : "guvenli"]),
      el("div", {}, el("h2", { text: r.saldiri ? "SQL Injection tespit edildi" : "Saldırı bulunmadı" }), el("p", { text: r.oneri })),
      el("div", { class: "deger" }, el("b", { text: yuzde(r.guven) }), el("span", { text: r.karar_kaynagi === "kural" ? "modelin saldırı olasılığı" : "modelin güveni" })),
      el("div", { class: "deger" }, el("b", { text: r.risk_puani + "/100" }), el("span", { text: "risk puanı" }))),
    r.uyari ? el("p", { class: "uyari", text: r.uyari }) : "",
    el("div", { class: "iki" },
      el("div", { class: "yigin" },
        el("div", { class: "kart" }, el("h2", { text: "Sorgudaki şüpheli unsurlar" }),
          r.kodlanmis ? el("p", { class: "soluk", text: "Girdi kodlanmıştı; aşağıda çözülmüş hali gösteriliyor." }) : "",
          vurgula(r.cozulmus, bul),
          ...(grup.size ? [...grup.values()].map(b => el("article", { class: "bulgu" },
            el("header", {}, el("strong", { text: b.baslik }), seviyeEtiketi({ 1: "Düşük", 2: "Orta", 3: "Yüksek", 4: "Kritik" }[b.agirlik])),
            el("p", { text: b.aciklama }), el("div", {}, ...b.parcalar.slice(0, 3).flatMap(p => [el("code", { text: p.trim() }), " "])))) : [el("p", { class: "soluk", text: "Bilinen bir saldırı kalıbı eşleşmedi." })]))),
      el("div", { class: "yigin" },
        el("div", { class: "kart" }, el("h2", { text: "Tehlike ciddiyeti" }),
          el("div", { class: "olcek" }, ...SEVIYE.map(s => el("span", s === r.seviye ? { class: "sv-" + s, "aria-current": "true", text: s } : { text: s })))
        ),
        el("div", { class: "kart" }, el("h2", { text: "Karara en çok etki eden parçalar" }),
          el("p", { class: "soluk", text: "Parça silindiğinde saldırı olasılığının ne kadar düştüğü." }),
          ...(etkili.length ? etkili.map(e => el("div", { class: "oy s" }, el("div", {}, el("code", { text: e.metin })), el("div", { class: "olcer" }, el("i", { style: `width:${Math.min(100, e.etki * 100)}%` })), el("output", { text: yuzde(e.etki) }))) : [el("p", { text: r.saldiri ? "Tek bir parça kararı değiştirmiyor; belirtiler sorgunun geneline yayılmış." : "Saldırı yönünde etki eden parça yok." })])),
        el("div", { class: "kart" }, el("h2", { text: "Modellerin görüşleri" }), el("p", { class: "soluk", text: "Saldırı olasılığı. Karar en iyi modele aittir." }),
          ...r.oylar.map(o => el("div", { class: "oy" + (o.olasilik >= .5 ? " s" : "") }, el(o.ad === r.model ? "strong" : "span", { text: o.ad }), el("div", { class: "olcer" }, el("i", { style: `width:${o.olasilik * 100}%` })), el("output", { text: yuzde(o.olasilik, 0) })))),
        el("div", { class: "alt" }, el("a", { class: "dugme ikincil", href: "#gecmis", text: "Geçmişi aç" }), el("a", { class: "dugme", href: "#girdi", text: "Yeni analiz" })))));
}

/* ---------- 4.3 modeller ---------- */
const ipucu = $("#ipucu");
function ipucuBagla(e, metin) {
  e.addEventListener("pointermove", o => { ipucu.textContent = metin; ipucu.hidden = false; ipucu.style.left = Math.min(o.clientX + 14, innerWidth - 290) + "px"; ipucu.style.top = o.clientY + 14 + "px"; });
  e.addEventListener("pointerleave", () => { ipucu.hidden = true; });
}
const OLCUT = [
  ["cv_f1_ort", "Çapraz doğrulama F1"], ["f1", "Test F1"], ["kesinlik", "Kesinlik"], ["duyarlilik", "Duyarlılık"], ["roc_auc", "ROC-AUC"],
  ["gizli_duyarlilik", "Gizlenmiş saldırıları yakalama"], ["saha", "Saha testi doğruluğu"], ["yanlis_alarm", "Yanlış alarm oranı"], ["tahmin_ms", "Tahmin süresi (ms)"],
];
const deger = (m, k) => k === "saha" ? m.saha.dogruluk : m[k];
function cubukGrafik(meta, k) {
  const l = Object.entries(meta.modeller), W = 560, sol = 218, sag = 70, h = 40, H = l.length * h + 34, ms = k === "tahmin_ms", kucuk = ms || k === "yanlis_alarm";
  const ds = l.map(([, m]) => deger(m, k)); let alt = 0, ust = 1;
  if (kucuk) ust = Math.max(...ds) * 1.1 || 1;
  const x = v => sol + (v - alt) / (ust - alt) * (W - sol - sag), s = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": OLCUT.find(o => o[0] === k)[1] + " karşılaştırması" });
  l.forEach(([ad, m], i) => {
    const v = deger(m, k), y = i * h + 8, w = Math.max(2, x(v) - sol), iyi = ad === meta.en_iyi, yz = ms ? sayi(v, 1) : k === "yanlis_alarm" ? yuzde(v, 2) : sayi(v, 4);
    s.append(sv("text", { x: sol - 12, y: y + 17, "text-anchor": "end", ...(iyi ? { "font-weight": 700 } : {}) }, m.ad.replace(" (yalnız yapısal)", "").replace(" (kalibre)", "")));
    const r = sv("path", { d: `M${sol} ${y}h${Math.max(0, w - 4)}q4 0 4 4v16q0 4-4 4h-${Math.max(0, w - 4)}z`, fill: iyi ? "#257de0" : "#a9c9ef" }), hedef = sv("rect", { x: 0, y: y - 8, width: W, height: h, fill: "transparent" });
    ipucuBagla(hedef, `${m.ad}: ${yz}${ms ? " ms" : ""}`); s.append(r, sv("text", { x: sol + w + 8, y: y + 17 }, yz), hedef);
  });
  s.append(sv("line", { x1: sol, x2: sol, y1: 0, y2: H - 26, stroke: "#9fb3aa" }));
  s.append(sv("text", { x: sol, y: H - 6, class: "eks" }, kucuk ? "Düşük değer daha iyidir" : "0 ile 1 arası, yüksek değer daha iyidir")); return s;
}
function zorlukGrafik(meta) {
  const l = [...Object.values(meta.modeller), meta.referanslar.ham_metin], W = 560, sol = 218, sag = 22, h = 40, H = l.length * h + 40, alt = .3;
  const x = v => sol + (Math.max(v, alt) - alt) / (1 - alt) * (W - sol - sag), s = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Kolay ve zor testlerde başarı" });
  for (let t = 3; t <= 10; t += 1) { const v = t / 10; if (t % 2 === 0 || t === 3) { s.append(sv("line", { x1: x(v), x2: x(v), y1: 0, y2: H - 32, stroke: "#e1e7e3" }), sv("text", { x: x(v), y: H - 12, "text-anchor": "middle", class: "eks" }, v.toLocaleString("tr-TR"))); } }
  l.forEach((m, i) => {
    const y = i * h + 18, d = [["Test F1", m.f1, "#257de0"], ["Biçimi değiştirilmiş test F1", m.bicim_f1, "#f47230"], ["Gizlenmiş saldırıları yakalama", m.gizli_duyarlilik, "#00b894"]], vs = d.map(a => a[1]);
    s.append(sv("text", { x: sol - 12, y: y + 5, "text-anchor": "end" }, m === meta.referanslar.ham_metin ? "Ham metin (referans)" : m.ad.replace(" (yalnız yapısal)", "").replace(" (kalibre)", "")), sv("line", { x1: x(Math.min(...vs)), x2: x(Math.max(...vs)), y1: y, y2: y, stroke: "#dbe3de", "stroke-width": 2 }));
    d.forEach(([ad, v, renk], j) => { const c = sv("circle", { cx: x(v), cy: y + (j - 1) * 8, r: 5.5, fill: renk, stroke: "#fff", "stroke-width": 2 }); ipucuBagla(c, `${m.ad} – ${ad}: ${sayi(v)}`); s.append(c); });
  }); return s;
}
let meta;
async function modelYukle() {
  const kap = $("#model-icerik"); if (meta) return;
  try { meta = await api("/api/modeller"); } catch (e) { kap.replaceChildren(el("p", { class: "hata", text: e.message })); return; }
  const l = Object.entries(meta.modeller), b = meta.modeller[meta.en_iyi];
  const grafik = el("div"), olcut = el("select", { "aria-label": "Grafik ölçütü", onchange() { grafik.replaceChildren(cubukGrafik(meta, this.value)); } }, ...OLCUT.map(([k, a]) => el("option", { value: k, text: a })));
  olcut.value = "gizli_duyarlilik"; grafik.append(cubukGrafik(meta, olcut.value));
  const matris = el("div"), mSec = el("select", { "aria-label": "Karışıklık matrisi modeli", onchange: () => matrisCiz() }, ...l.map(([k, m]) => el("option", { value: k, text: m.ad }))); mSec.value = meta.en_iyi;
  const matrisCiz = () => { const k = meta.modeller[mSec.value].karisiklik, n = v => v.toLocaleString("tr-TR"); matris.replaceChildren(el("div", { class: "matris" }, el("span"), el("div", { class: "h", text: "Tahmin: normal" }), el("div", { class: "h", text: "Tahmin: saldırı" }), el("div", { text: "Gerçek: normal" }), el("div", { class: "h d" }, el("b", { text: n(k.tn) }), "doğru"), el("div", { class: "h y" }, el("b", { text: n(k.fp) }), "yanlış alarm"), el("div", { text: "Gerçek: saldırı" }), el("div", { class: "h y" }, el("b", { text: n(k.fn) }), "kaçırılan"), el("div", { class: "h d" }, el("b", { text: n(k.tp) }), "yakalanan"))); }; matrisCiz();
  const h = meta.referanslar.ham_metin;
  kap.replaceChildren(
    el("div", { class: "kart eniyi" }, el("h2", { text: "En iyi model: " + b.ad }), el("p", { text: meta.secim_nedeni }), el("p", { class: "soluk", text: meta.secim_olcutu })),
    el("div", { class: "kart" }, el("h2", { text: "Karşılaştırma tablosu" }), el("div", { class: "tablo-kap" }, el("table", {}, el("thead", {}, el("tr", {}, ...["Model", "Seçim puanı", "CV F1", "Test F1", "Kesinlik", "Duyarlılık", "Yanlış alarm", "Gizlenmiş", "Saha", "Süre (ms)"].map((t, i) => el("th", { class: i ? "say" : "", text: t })))),
      el("tbody", {}, ...l.map(([k, m]) => el("tr", { class: k === meta.en_iyi ? "iyi" : "" }, el("td", { text: m.ad }), ...[sayi(m.secim_puani), sayi(m.cv_f1_ort), sayi(m.f1), sayi(m.kesinlik), sayi(m.duyarlilik), yuzde(m.yanlis_alarm, 2), yuzde(m.gizli_duyarlilik), yuzde(m.saha.dogruluk), sayi(m.tahmin_ms, 1)].map(t => el("td", { class: "say", text: t })))))))),
    el("div", { class: "grafikler" },
      el("div", { class: "kart" }, el("div", { class: "basli" }, el("h2", { text: "Ölçüte göre karşılaştırma" }), olcut), grafik),
      el("div", { class: "kart" }, el("h2", { text: "Test zorlaşınca başarı ne oluyor?" }), el("div", { class: "aciklama" }, ...[["Test F1", "#257de0"], ["Harf boyu değiştirilmiş F1", "#f47230"], ["Gizlenmiş saldırı yakalama", "#00b894"]].map(([a, r]) => el("span", {}, el("i", { style: "background:" + r }), a))), zorlukGrafik(meta), el("p", { class: "soluk", text: `Metin normalleştirilmezse test F1 ${sayi(h.f1)} görünür, fakat harf boyu değişince ${sayi(h.bicim_f1)} değerine düşer.` })),
      el("div", { class: "kart" }, el("div", { class: "basli" }, el("h2", { text: "Karışıklık matrisi (test kümesi)" }), mSec), matris),
      el("div", { class: "kart" }, el("h2", { text: "Veri ve ölçüm ortamı" }), el("table", {}, el("tbody", {}, ...[["Eğitim örneği", meta.veri.egitim], ["Test örneği", meta.veri.test], ["Gizlenmiş saldırı (test)", meta.veri.gizli_test], ["Elle yazılmış saha testi", meta.veri.saha]].map(([a, v]) => el("tr", {}, el("td", { text: a }), el("td", { class: "say", text: v.toLocaleString("tr-TR") }))), el("tr", {}, el("td", { text: "Python / scikit-learn" }), el("td", { class: "say", text: `${meta.ortam.python} / ${meta.ortam.sklearn}` })))))));
}

/* ---------- 4.4 geçmiş ---------- */
let sayfa = 1, gZaman, gSira = 0;
async function gecmisYukle() {
  const sira = ++gSira, p = new URLSearchParams({ arama: $("#g-ara").value, sonuc: $("[name=sonuc]:checked").value, seviye: $("#g-seviye").value, sayfa, boyut: 12 });
  const govde = $("#g-tablo tbody"), bos = $("#g-bos"); let d;
  try { d = await api("/api/gecmis?" + p); } catch (e) { bos.textContent = e.message; bos.hidden = false; return; }
  if (sira !== gSira) return;
  for (const k in d.ozet) $("#oz-" + k).textContent = d.ozet[k];
  const son = Math.max(1, Math.ceil(d.toplam / d.boyut)); if (sayfa > son) { sayfa = son; return gecmisYukle(); }
  govde.replaceChildren(...d.kayitlar.map(k => el("tr", {}, el("td", { text: k.id }), el("td", { text: new Date(k.zaman).toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" }) }),
    el("td", { class: "sorgu" }, el("button", { type: "button", text: k.sorgu, title: "Girdi ekranında aç", onclick() { alan.value = k.sorgu; degisti(); location.hash = "girdi"; } })),
    el("td", {}, el("span", { class: "etiket sv-" + (k.saldiri ? "Kritik" : "Güvenli"), text: k.saldiri ? "Saldırı" : "Normal" })), el("td", { text: yuzde(k.guven) }), el("td", {}, seviyeEtiketi(k.seviye)),
    el("td", {}, el("button", { class: "sil", type: "button", text: "Sil", "aria-label": `${k.id} numaralı kaydı sil`, async onclick() { await api("/api/gecmis/" + k.id, { method: "DELETE" }); gecmisYukle(); } })))));
  bos.hidden = d.toplam > 0; bos.textContent = d.ozet.hepsi ? "Bu aramaya uyan kayıt yok." : "Geçmiş boş. Yaptığınız analizler burada listelenir.";
  $("#g-temizle").disabled = !d.ozet.hepsi;
  $("#g-sayfa").replaceChildren(...(son > 1 ? [el("button", { class: "dugme ikincil", text: "Önceki", ...(sayfa === 1 ? { disabled: "" } : {}), onclick() { sayfa--; gecmisYukle(); } }), el("span", { text: `${sayfa} / ${son}` }), el("button", { class: "dugme ikincil", text: "Sonraki", ...(sayfa === son ? { disabled: "" } : {}), onclick() { sayfa++; gecmisYukle(); } })] : []));
}
const bastan = () => { sayfa = 1; gecmisYukle(); };
$("#g-ara").addEventListener("input", () => { clearTimeout(gZaman); gZaman = setTimeout(bastan, 180); });
document.querySelectorAll("[name=sonuc]").forEach(r => r.addEventListener("change", bastan)); $("#g-seviye").addEventListener("change", bastan);
$("#g-temizle").addEventListener("click", () => { $("#onay-metin").textContent = `${$("#oz-hepsi").textContent} kayıt silinecek. Bu işlem geri alınamaz.`; $("#onay").returnValue = ""; $("#onay").showModal(); });
$("#onay").addEventListener("close", async function () { if (this.returnValue === "evet") { await api("/api/gecmis", { method: "DELETE" }); bastan(); } });

/* ---------- üst bant deseni (kapaktaki noktalı halkalar) ---------- */
function desen() {
  const c = $("#desen"), o = devicePixelRatio || 1, W = c.offsetWidth, H = c.offsetHeight, x = c.getContext("2d"); c.width = W * o; c.height = H * o; x.scale(o, o); x.fillStyle = "#e6cdb8";
  for (const [ox, oy, yon] of [[W * .47, H * 1.5, 1], [W * 1.0, -H * .3, -1]]) for (let i = 0; i < 16; i++) for (let a = 0; a < 6.283; a += .045) {
    const R = 60 + i * 9; x.globalAlpha = .13 + .3 * Math.abs(Math.sin(a + i * .12)); x.fillRect(ox + Math.cos(a) * R * 1.5 + i * 7 * yon, oy + Math.sin(a + i * .1) * R * .8, 1.3, 1.3);
  }
}
addEventListener("resize", desen); addEventListener("hashchange", git); desen(); canliYaz({ durum: "bos", olasilik: 0 }); git();
