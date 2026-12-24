"use strict";
const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const BT = "`";
let D = { ayarlar: {}, dizin: [], dosyalar: [] };
let kirli = false;
let parser = null;
try { parser = new MicronParser(true, false); } catch (e) { console.warn(e); }

const TEMA = {
  yesil: { ad: "Yeşil terminal", v: "0f0", s: "080", b: "fb0", y: "ddd", z: "666" },
  amber: { ad: "Amber", v: "fb0", s: "a60", b: "0df", y: "ddd", z: "666" },
  teletext: { ad: "Teletext", v: "0ff", s: "088", b: "ff0", y: "fff", z: "777" },
  mavi: { ad: "Mavi", v: "5af", s: "37a", b: "fd4", y: "ddd", z: "667" },
  mor: { ad: "Mor", v: "c8f", s: "86b", b: "0fd", y: "ddd", z: "666" },
  kirmizi: { ad: "Kırmızı", v: "f66", s: "a33", b: "fc6", y: "ddd", z: "666" },
  beyaz: { ad: "Beyaz", v: "fff", s: "999", b: "fb0", y: "eee", z: "777" },
};
function temaOrnek(t) {
  const T = TEMA[t], r = (c, x, b) => `<span style="color:#${c}${b ? ";font-weight:700" : ""}">${x}</span>`;
  return [r(T.v, "+----------------+"), r(T.v, "| ") + r(T.v, "AFO", 1) + r(T.v, "      21:15 |"), r(T.v, "+----------------+"),
    r(T.s, "SYS> ") + r(T.v, "LoRa: ONLINE"), "", r(T.b, ":: ANA MENÜ ::", 1), r(T.y, "» Yazılar"), r(T.y, "» Hava durumu")].join("\n");
}
const AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
const GUNLER = ["Pazar", "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];

/* ---------------- yardımcılar ---------------- */
async function api(yol, govde, yontem) {
  const o = { method: yontem || (govde !== undefined ? "POST" : "GET"), headers: {} };
  if (govde instanceof FormData) o.body = govde;
  else if (govde !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(govde); }
  const r = await fetch(yol, o);
  let j = {};
  try { j = await r.json(); } catch (e) { }
  if (r.status === 401) { girisGoster(); throw new Error("Giriş gerekli"); }
  if (!r.ok) throw new Error(j.hata || ("Hata " + r.status));
  return j;
}
let bTimer;
function bildir(m, kotu) {
  const b = $("#bildirim"); b.textContent = m; b.className = "bildirim goster" + (kotu ? " kotu" : "");
  clearTimeout(bTimer); bTimer = setTimeout(() => b.className = "bildirim", 2600);
}
function hataYakala(e) { bildir(e.message || String(e), true); }
function micron(m) {
  if (!parser) return "<pre>" + esc(m) + "</pre>";
  try { return parser.convertMicronToHtml(m); } catch (e) { return "<pre>" + esc(m) + "</pre>"; }
}
const TR = { "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "Ç": "c", "Ğ": "g", "İ": "i", "Ö": "o", "Ş": "s", "Ü": "u", "â": "a", "î": "i", "û": "u" };
function slug(s) {
  s = String(s || "").replace(/[çğıöşüÇĞİÖŞÜâîû]/g, c => TR[c]).toLowerCase();
  s = s.replace(/[^a-z0-9_\-\/]+/g, "-").replace(/-{2,}/g, "-");
  return s.split("/").map(p => p.replace(/^[-_]+|[-_]+$/g, "")).filter(Boolean).join("/").slice(0, 80);
}
function simdi() {
  const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}
function tarihUzun(s) {
  const d = new Date(s); if (isNaN(d)) return s;
  return `${d.getDate()} ${AYLAR[d.getMonth() + 1]} ${d.getFullYear()}, ${GUNLER[d.getDay()]}`;
}
function tarihKisa(s) { return (s || "").slice(8, 10) + "." + (s || "").slice(5, 7) + "." + (s || "").slice(0, 4); }
function kb(n) { return n < 1024 ? n + " B" : (n / 1024).toFixed(1) + " KB"; }
function bayt(s) { return new TextEncoder().encode(s).length; }
function loraSn(n) { return Math.max(1, Math.round(n / 300)); } // ~300 B/sn (SF9 / 250 kHz, gözlemlenen)
function modal(html, kur) {
  $("#modalIc").innerHTML = html; $("#modal").classList.remove("gizli");
  if (kur) kur($("#modalIc"));
}
function modalKapat() { $("#modal").classList.add("gizli"); }
$("#modal").addEventListener("click", e => { if (e.target.id === "modal") modalKapat(); });
function tumSayfalar() {
  const l = D.dosyalar.filter(f => f.yol.endsWith(".mu")).map(f => ":/page/" + f.yol);
  return [...new Set(l)];
}

/* ---------------- giriş ---------------- */
function girisGoster() { $("#uyg").classList.add("gizli"); $("#giris").classList.remove("gizli"); setTimeout(() => $("#sifre").focus(), 50); }
$("#girisForm").addEventListener("submit", async e => {
  e.preventDefault();
  try { await api("/api/giris", { sifre: $("#sifre").value }); $("#sifre").value = ""; basla(); }
  catch (er) { $("#girisHata").textContent = er.message; }
});
$("#cikis").onclick = async () => { await api("/api/cikis", {}); location.reload(); };
window.addEventListener("beforeunload", e => { if (kirli) { e.preventDefault(); e.returnValue = ""; } });

async function yenile() { D = await api("/api/durum"); }
async function basla() {
  try { await yenile(); } catch (e) { return; }
  $("#giris").classList.add("gizli"); $("#uyg").classList.remove("gizli");
  sekme(location.hash.slice(1) || "yazilar");
}
$$("#sekmeler button").forEach(b => b.onclick = () => {
  if (kirli && !confirm("Kaydedilmemiş değişiklikler var. Çıkılsın mı?")) return;
  kirli = false; sekme(b.dataset.s);
});
function sekme(ad) {
  const fn = SEKME[ad.split("/")[0]] || SEKME.yazilar;
  const bas = ({ yazi: "yazilar", sayfa: "sayfalar" })[ad.split("/")[0]] || ad.split("/")[0];
  $$("#sekmeler button").forEach(b => b.classList.toggle("aktif", b.dataset.s === bas));
  history.replaceState(null, "", "#" + ad);
  fn(ad.split("/")[1]);
  window.scrollTo(0, 0);
}

/* ---------------- listeler ---------------- */
function liste(tur) {
  const ogeler = D.dizin.filter(x => x.tur === tur).sort((a, b) => (b.tarih || "").localeCompare(a.tarih || ""));
  const ad = tur === "yazi" ? "Yazılar" : "Sayfalar";
  $("#icerik").innerHTML = `
  <div class="ust"><h2>${ad} <small class="rozet">${ogeler.length}</small></h2>
    <div class="satir dar" style="flex:0"><input id="ara" placeholder="Ara…" style="width:180px"><button class="ana" id="yeni">+ Yeni ${tur === "yazi" ? "yazı" : "sayfa"}</button></div></div>
  <div class="kart liste" id="lst"></div>`;
  const ciz = () => {
    const q = $("#ara").value.toLowerCase();
    const f = ogeler.filter(x => !q || (x.baslik + x.yol).toLowerCase().includes(q));
    $("#lst").innerHTML = f.length ? f.map(x => `
      <div class="oge" data-id="${x.id}">
        <div class="b"><b>${esc(x.baslik)}</b><small>${tarihKisa(x.tarih)} · /page/${esc(x.yol)}.mu · ${kb(x.boyut || 0)}</small></div>
        ${(D.ayarlar.menu || []).some(m => m.hedef === ":/page/" + x.yol + ".mu") ? '<span class="rozet">menüde</span>' : ""}<span class="rozet ${x.durum === "yayinda" ? "yayin" : "taslak"}">${x.durum === "yayinda" ? "yayında" : "taslak"}</span>
      </div>`).join("") : `<div class="ipucu" style="padding:10px">Henüz ${ad.toLowerCase()} yok.</div>`;
    $$(".oge", $("#lst")).forEach(o => o.onclick = () => sekme(tur + "/" + o.dataset.id));
  };
  $("#ara").oninput = ciz; ciz();
  $("#yeni").onclick = () => editor({ tur });
}

/* ---------------- editör ---------------- */
const ARAC = [
  ["H", "Başlık (her basışta H1 → H2 → H3 → yok)", () => baslikDongu()],
  ["<b>K</b>", "Kalın", () => sar(BT + "!", BT + "!")],
  ["<i>İ</i>", "İtalik", () => sar(BT + "*", BT + "*")],
  ["🎨", "Renk", () => renkSec("F")],
  ["🔗", "Link", () => linkDiyalog()],
  ["🖼", "Resim", () => resimDiyalog()],
  ["•", "Liste", () => satirOnEk(" • ", false)],
  ["—", "Ayraç", () => ekle("\n-\n")],
  ["⋯", "Diğer", () => digerAraclar()],
];
const DIGER = [
  ["Altı çizili", () => sar(BT + "_", BT + "_")],
  ["Zemin rengi", () => renkSec("B")],
  ["Ortala", () => hizala("c")],
  ["Sağa yasla", () => hizala("r")],
  ["Süslü ayraç", () => ayracSec()],
  ["Tablo", () => ekle("\n" + BT + "t\n| Başlık | Değer |\n| ------ | ----: |\n| Satır  | 1 |\n" + BT + "t\n")],
  ["Katlanır bölüm", () => ekle("\n" + BT + "->Detaylar\nGizli metin buraya.\n")],
  ["Düz metin bloğu", () => sar("\n" + BT + "=\n", "\n" + BT + "=\n")],
  ["Biçimi sıfırla", () => ekle(BT + BT)],
  ["Markdown → micron", () => mdCevir()],
  ["Micron yardımı", () => yardim()],
];
function digerAraclar() {
  const t = ta(); const a = t.selectionStart, b = t.selectionEnd;
  modal(`<h2>Diğer</h2><div class="diger">${DIGER.map((d, i) => `<button data-i="${i}">${d[0]}</button>`).join("")}</div>`, k => {
    $$("button[data-i]", k).forEach(x => x.onclick = () => { modalKapat(); t.focus(); t.selectionStart = a; t.selectionEnd = b; DIGER[+x.dataset.i][1](); });
  });
}
function baslikDongu() {
  const t = ta(); t.focus();
  const [a, b] = satirAraligi();
  const l = t.value.slice(a, b), n = (l.match(/^>*/)[0].length + 1) % 4;
  t.setRangeText(">".repeat(n) + l.replace(/^>+/, ""), a, b, "end"); degisti();
}
let ED = null; // { ta, x, guncelle }

function ta() { return ED.ta; }
function degisti() { kirli = true; ED.guncelle(); }
function ekle(s) {
  const t = ta(); t.focus();
  const a = t.selectionStart, b = t.selectionEnd;
  t.setRangeText(s, a, b, "end"); degisti();
}
function sar(on, son) {
  const t = ta(); t.focus();
  const a = t.selectionStart, b = t.selectionEnd, sec = t.value.slice(a, b) || "metin";
  t.setRangeText(on + sec + son, a, b, "select");
  t.selectionStart = a + on.length; t.selectionEnd = a + on.length + sec.length; degisti();
}
function satirAraligi() {
  const t = ta(), v = t.value;
  let a = v.lastIndexOf("\n", t.selectionStart - 1) + 1;
  let b = v.indexOf("\n", t.selectionEnd); if (b < 0) b = v.length;
  return [a, b];
}
function satirOnEk(on, baslik) {
  const t = ta(); t.focus();
  const [a, b] = satirAraligi();
  const yeni = t.value.slice(a, b).split("\n").map(l => {
    if (baslik) { const c = l.replace(/^>+/, ""); return l.startsWith(on) && !l.startsWith(on + ">") ? c : on + c; }
    return l.startsWith(on) ? l.slice(on.length) : on + l;
  }).join("\n");
  t.setRangeText(yeni, a, b, "select"); degisti();
}
function hizala(h) {
  const t = ta(); t.focus();
  const [a, b] = satirAraligi();
  const ic = t.value.slice(a, b).replace(/^`[clra]/gm, "");
  t.setRangeText(BT + h + ic + "\n" + BT + "a", a, b, "end"); degisti();
}
const PALET = ["fff", "ddd", "aaa", "666", "333", "000", "f00", "f60", "fb0", "ff0", "9f0", "0f0", "0fa", "0ff", "09f", "06f", "00f", "60f", "a0f", "f0f", "f08", "a50", "080", "088"];
function renkSec(tip) {
  const t = ta(); const a = t.selectionStart, b = t.selectionEnd;
  modal(`<h2>${tip === "F" ? "Yazı rengi" : "Zemin rengi"}</h2>
    <div class="renkler">${PALET.map(c => `<button data-c="${c}" style="background:#${c}" title="#${c}"></button>`).join("")}</div>
    <div class="satir"><input type="color" id="ozel" value="#39ff7a"><button class="dar" id="ozelBtn">Bu rengi kullan</button></div>
    <div class="ipucu">Micron 3 haneli renk kullanır (ör. f80). Seçili metin yoksa etiket imlece eklenir.</div>`, k => {
    const uygula = c => {
      modalKapat(); t.focus(); t.selectionStart = a; t.selectionEnd = b;
      if (a === b) ekle(BT + tip + c); else sar(BT + tip + c, BT + tip.toLowerCase());
    };
    $$(".renkler button", k).forEach(x => x.onclick = () => uygula(x.dataset.c));
    $("#ozelBtn", k).onclick = () => {
      const h = $("#ozel", k).value.slice(1);
      uygula([0, 2, 4].map(i => Math.round(parseInt(h.substr(i, 2), 16) / 17).toString(16)).join(""));
    };
  });
}
function ayracSec() {
  const t = ta(); const a = t.selectionStart, b = t.selectionEnd;
  const l = ["-", "-═", "-∿", "-·", "-*", "-="];
  modal(`<h2>Ayraç</h2><div class="satir">${l.map(x => `<button class="dar" data-x="${esc(x)}" style="font-family:var(--mono)">${esc(x.length > 1 ? x[1].repeat(8) : "────────")}</button>`).join("")}</div>`, k => {
    $$("button[data-x]", k).forEach(x => x.onclick = () => { modalKapat(); t.focus(); t.selectionStart = a; t.selectionEnd = b; ekle("\n" + x.dataset.x + "\n"); });
  });
}
function linkDiyalog() {
  const t = ta(); const a = t.selectionStart, b = t.selectionEnd;
  const sec = t.value.slice(a, b).replace(/`[FB][0-9a-fA-F]{3}|`[!*_=fbclra`]|^>+/g, "").replace(/`/g, "");
  const icler = D.dizin.filter(x => x.durum === "yayinda").map(x => [":/page/" + x.yol + ".mu", x.baslik]);
  const diger = tumSayfalar().filter(h => !icler.find(i => i[0] === h)).map(h => [h, h.replace(":/page/", "")]);
  modal(`<h2>Link ekle</h2>
    <label>Görünen yazı</label><input id="lE" value="${esc(sec)}" placeholder="ör. Hava durumu">
    <label>Hedef</label><select id="lS"><option value="">— listeden seç —</option>
      <optgroup label="CMS içerikleri">${icler.map(i => `<option value="${esc(i[0])}">${esc(i[1])}</option>`).join("")}</optgroup>
      <optgroup label="Diğer sayfalar">${diger.map(i => `<option value="${esc(i[0])}">${esc(i[1])}</option>`).join("")}</optgroup>
      <optgroup label="Dosyalar">${D.dosyalar.filter(f => !f.yol.endsWith(".mu")).map(f => `<option value=":/media/${esc(f.yol)}">${esc(f.yol)}</option>`).join("")}</optgroup>
    </select>
    <label>ya da adres</label><input id="lH" placeholder=":/page/x.mu  ·  HASH:/page/index.mu  ·  #bolum">
    <div class="secenek"><input type="checkbox" id="lV" checked><span>Belirgin göster (altı çizili, renkli)</span></div>
    <div class="ipucu">Etikette <code>]</code> kullanılamaz (Columba linki keser); otomatik ( ) yapılır.</div>
    <div class="satir" style="margin-top:12px"><button class="ana" id="lOk">Ekle</button></div>`, k => {
    $("#lS", k).onchange = () => { $("#lH", k).value = $("#lS", k).value; if (!$("#lE", k).value) $("#lE", k).value = $("#lS", k).selectedOptions[0].text; };
    $("#lOk", k).onclick = () => {
      const h = $("#lH", k).value.trim(); if (!h) return;
      const e = $("#lE", k).value.replace(/\]/g, ")").replace(/\[/g, "(").replace(/`/g, "'");
      let m = BT + "[" + (e ? e + BT : "") + h + "]";
      if ($("#lV", k).checked) m = BT + "F" + (TEMA[D.ayarlar.tema] || TEMA.yesil).v + BT + "_" + m + BT + "_" + BT + "f";
      modalKapat(); t.focus(); t.selectionStart = a; t.selectionEnd = b; ekle(m);
    };
  });
}
function resimDiyalog() {
  const t = ta(); const a = t.selectionStart, b = t.selectionEnd;
  const medya = D.dosyalar.filter(f => /\.(webp|png|jpe?g|gif)$/i.test(f.yol));
  modal(`<h2>Resim</h2>
    <div class="ipucu">LoRa'da her 1 KB ≈ 3–4 sn. Küçük ve gri tutmak hızlandırır.</div>
    <label>Yeni yükle</label><input type="file" id="rD" accept="image/*">
    <div class="satir"><div><label>Genişlik (px)</label><input type="number" id="rG" value="240"></div>
      <div><label>Kalite</label><input type="number" id="rK" value="40"></div>
      <div class="dar"><label>Gri</label><input type="checkbox" id="rGr" style="width:auto"></div></div>
    <label>Açıklama (alt yazı)</label><input id="rA" placeholder="ör. Karahallı'dan kar manzarası">
    <div class="secenek"><input type="checkbox" id="rT" checked><span>Tam genişlik ve ortalı</span></div>
    <div class="satir" style="margin-top:10px"><button class="ana" id="rY">Yükle ve ekle</button></div>
    ${medya.length ? `<label>Var olanlar</label><div class="liste">${medya.map(f => `<div class="oge" data-y="${esc(f.yol)}"><img src="/media/${esc(f.yol)}" style="width:48px;height:36px;object-fit:cover;border-radius:4px"><div class="b"><b>${esc(f.yol)}</b><small>${kb(f.boyut)} · ≈${loraSn(f.boyut)} sn</small></div></div>`).join("")}</div>` : ""}`, k => {
    const yerlestir = yol => {
      const alt = ($("#rA", k).value || "Resim").replace(/`/g, "'");
      const op = $("#rT", k).checked ? BT + "w=n" + BT + "a=c" : "";
      modalKapat(); t.focus(); t.selectionStart = a; t.selectionEnd = b;
      ekle("\n" + BT + "(" + alt + op + BT + ":/media/" + yol + ")\n");
    };
    $$(".oge", k).forEach(o => o.onclick = () => yerlestir(o.dataset.y));
    $("#rY", k).onclick = async () => {
      const f = $("#rD", k).files[0]; if (!f) return bildir("Dosya seç", true);
      const fd = new FormData(); fd.append("dosya", f); fd.append("genislik", $("#rG", k).value); fd.append("kalite", $("#rK", k).value);
      fd.append("gri", $("#rGr", k).checked ? "1" : "0"); fd.append("ad", slug(($("#rA", k).value || f.name.replace(/\.[^.]+$/, "")).slice(0, 40)));
      try {
        const r = await api("/api/medya", fd); await yenile();
        bildir(`${r.yol} · ${kb(r.boyut)} · ≈${loraSn(r.boyut)} sn LoRa`); yerlestir(r.yol);
      } catch (e) { hataYakala(e); }
    };
  });
}
function mdCevir() {
  const t = ta();
  const secili = t.selectionStart !== t.selectionEnd;
  const [a, b] = secili ? [t.selectionStart, t.selectionEnd] : [0, t.value.length];
  let kod = false;
  const out = t.value.slice(a, b).split("\n").map(l => {
    if (/^```/.test(l)) { kod = !kod; return BT + "="; }
    if (kod) return l;
    let m;
    if ((m = l.match(/^(#{1,6})\s+(.*)$/))) return ">".repeat(Math.min(3, m[1].length)) + m[2];
    if (/^\s*([-*_])\s*\1\s*\1[\s\1]*$/.test(l)) return "-";
    l = l.replace(/^\s*[-*+]\s+/, " • ");
    l = l.replace(/^>\s?(.*)$/, BT + "F888│ $1" + BT + "f");
    l = l.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (_, al, u) => BT + "(" + (al || "Resim") + BT + u + ")");
    l = l.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, e, u) => BT + "[" + e + BT + u + "]");
    l = l.replace(/\*\*(.+?)\*\*|__(.+?)__/g, (_, x, y) => BT + "!" + (x || y) + BT + "!");
    l = l.replace(/(^|[^*\w])\*([^*\n]+?)\*(?!\*)/g, (_, p, x) => p + BT + "*" + x + BT + "*");
    l = l.replace(/(^|\W)_([^_\n]+?)_(?=\W|$)/g, (_, p, x) => p + BT + "*" + x + BT + "*");
    l = l.replace(/`([^`\n]+)`(?![!*_FfBbclra=\[<(])/g, (_, x) => BT + "F0df" + x + BT + "f");
    return l;
  }).join("\n");
  t.setRangeText(out, a, b, "select"); degisti(); bildir("Markdown çevrildi");
}
function yardim() {
  const ornek = [["`!kalın`!", "Kalın"], ["`*italik`*", "İtalik"], ["`_altı çizili`_", "Altı çizili"], ["`Ff80turuncu`f", "Yazı rengi (3 hane)"], ["`B033zemin`b", "Zemin rengi"], ["``", "Tüm biçimi sıfırla"],
  [">Başlık  >>Alt  >>>Alt-alt", "Bölüm başlıkları (satır başında)"], ["`c  `l  `r  `a", "Ortala / sola / sağa / varsayılan"], ["-  -═  -∿", "Ayraç çizgi"],
  ["`[Etiket`:/page/x.mu]", "Link"], ["`[Git`#bolum]", "Sayfa içi bağlantı"], ["`(Açıklama`:/media/medya/x.webp)", "Resim (webp)"], ["`<20|alan`>", "Form alanı"], ["`=  …  `=", "Düz metin bloğu"], ["# yorum", "Görünmeyen satır"], ["`t … `t", "Tablo (Columba'da dene)"], ["`->Başlık", "Kapalı katlanır bölüm"]];
  modal(`<h2>Micron kısa rehber</h2><table>${ornek.map(o => `<tr><td class="m">${esc(o[0])}</td><td>${esc(o[1])}</td></tr>`).join("")}</table>
    <div class="ipucu">Ters tırnak (\`) etiket başlatır. Satır başı etiketleri (&gt;, -, #) yalnız satırın en başında çalışır.</div>`);
}

async function editor(x) {
  const yeni = !x.id;
  let veri = yeni ? { tur: x.tur, baslik: "", yol: "", tarih: simdi(), durum: "taslak", onbellek: null, govde: "", surumler: [] }
    : await api("/api/icerik/" + x.id).catch(hataYakala);
  if (!veri) return;
  const parca = (veri.yol || "").split("/");
  let dosyaElle = !yeni;
  const klasorler = [...new Set(D.dizin.map(k => k.yol.includes("/") ? k.yol.split("/").slice(0, -1).join("/") : "").filter(Boolean).concat(["blog", "ilce", "acil", "rehber"]))];
  const T = TEMA[D.ayarlar.tema] || TEMA.yesil;
  const tur = veri.tur;
  $("#icerik").innerHTML = `
  <div class="ust"><h2>${yeni ? (tur === "yazi" ? "Yeni yazı" : "Yeni sayfa") : "Düzenle"}</h2>
    <div class="satir dar eylem" style="flex:0;flex-wrap:nowrap">
      <button id="geri" class="ince">‹ Liste</button>
      ${yeni ? "" : `${veri.durum === "yayinda" ? '<button id="tam" class="ince">Gerçek sayfa</button>' : ""}<button id="surum" class="ince">Sürümler (${veri.surumler.length})</button><button id="sil" class="ince tehlike">Sil</button>`}
      <button id="kaydet" class="ana">Kaydet</button></div></div>
  <div class="kart">
    <label>Başlık</label><input id="fB" value="${esc(veri.baslik)}" placeholder="Başlık" maxlength="120">
    <div class="satir">
      <div><label>Tarih</label><input type="datetime-local" id="fT" value="${esc(veri.tarih)}"></div>
      <div><label>Durum</label><select id="fS"><option value="taslak">Taslak</option><option value="yayinda">Yayında</option></select></div>
    </div>
    <div class="yollink" id="yolG"></div>
    <div class="secenek"><input type="checkbox" id="fM"><span>Ana menüde göster</span></div>
    <details class="ayrinti"><summary>Ayrıntılar (dosya adı, klasör, tür, önbellek)</summary>
    <div class="satir">
      <div><label>Klasör</label><input id="fK" list="klasorL" value="${esc(parca.length > 1 ? parca.slice(0, -1).join("/") : (yeni && tur === "yazi" ? "blog" : ""))}" placeholder="boş = kök"><datalist id="klasorL">${klasorler.map(k => `<option value="${esc(k)}">`).join("")}</datalist></div>
      <div><label>Dosya adı</label><input id="fD" value="${esc(parca[parca.length - 1] || "")}" placeholder="otomatik"></div>
    </div>
    <div class="satir">
      <div><label>Tür</label><select id="fTur"><option value="yazi">Yazı (Tüm yazılar'da görünür)</option><option value="sayfa">Sabit sayfa</option></select></div>
      <div><label>Önbellek (telefonda)</label><select id="fO"><option value="">Otomatik (1 saat)</option><option value="0">Her açılışta yenile</option><option value="600">10 dakika</option><option value="86400">1 gün</option><option value="604800">1 hafta</option></select></div>
    </div></details>
  </div>
  <div class="onizsekme"><button id="gYaz" class="aktif ince">Yaz</button><button id="gOn" class="ince">Önizle</button></div>
  <div class="editor">
    <div id="sol">
      <div class="arac" id="arac"></div>
      <textarea id="govde" spellcheck="false" placeholder="Yazmaya başla… (micron)">${esc(veri.govde)}</textarea>
      <div class="bilgi" id="bilgi"></div>
    </div>
    <div id="sag" class="gorunmez"><div class="telefon"><div class="ekran" id="onz"></div></div></div>
  </div>`;
  const menude = (D.ayarlar.menu || []).some(m => m.hedef === ":/page/" + veri.yol + ".mu");
  $("#fM").checked = yeni ? tur === "sayfa" : menude;
  $("#fM").addEventListener("change", () => kirli = true);
  $("#fTur").value = tur; $("#fS").value = veri.durum; $("#fO").value = veri.onbellek ?? "";
  const arac = $("#arac");
  ARAC.forEach(a => {
    const b = document.createElement("button"); b.type = "button"; b.innerHTML = a[0]; b.title = a[1]; b.onclick = a[2]; arac.appendChild(b);
  });
  if (window.innerWidth > 860) $("#sag").classList.remove("gorunmez");
  $("#gYaz").onclick = () => { $("#sol").classList.remove("gorunmez"); $("#sag").classList.add("gorunmez"); $("#gYaz").classList.add("aktif"); $("#gOn").classList.remove("aktif"); };
  $("#gOn").onclick = () => { $("#sag").classList.remove("gorunmez"); $("#sol").classList.add("gorunmez"); $("#gOn").classList.add("aktif"); $("#gYaz").classList.remove("aktif"); ED.guncelle(); };

  let zam;
  ED = {
    ta: $("#govde"),
    guncelle() {
      clearTimeout(zam);
      zam = setTimeout(() => {
        const g = $("#govde").value, b = $("#fB").value;
        if (!dosyaElle) $("#fD").value = slug(b.replace(/\//g, "-"));
        const dAd = slug($("#fD").value.replace(/\.mu$/, "").replace(/\//g, "-"));
        const yol = dAd ? [slug($("#fK").value), dAd].filter(Boolean).join("/") : "";
        $("#yolG").innerHTML = yol ? `Link: <b>:/page/${esc(yol)}.mu</b>` : "Link: başlık ya da dosya adı yazınca oluşur";
        const ust = BT + "F" + T.b + BT + "!" + b.replace(/`/g, "'") + BT + "!" + BT + "f\n" + ($("#fTur").value === "yazi" ? BT + "F" + T.z + tarihUzun($("#fT").value) + BT + "f\n" : "") + "\n";
        $("#onz").innerHTML = micron(ust + g);
        const n = bayt(g) + 700;
        $("#bilgi").innerHTML = `<span>${g.split("\n").length} satır</span><span>${kb(bayt(g))}</span><span class="${n > 3500 ? "kotu" : ""}">sayfa ≈ ${kb(n)} · LoRa ≈ ${loraSn(n)} sn</span>${n > 3500 ? '<span class="kotu">LoRa için uzun, bölmeyi düşün</span>' : ""}`;
      }, 120);
    }
  };
  ["#fB", "#fK", "#fT", "#fTur", "#govde"].forEach(s => $(s).addEventListener("input", degisti));
  $("#fD").addEventListener("input", () => { dosyaElle = !!$("#fD").value; degisti(); });
  ["#fS", "#fO"].forEach(s => $(s).addEventListener("change", () => kirli = true));
  $("#govde").addEventListener("keydown", e => {
    if (e.key === "Tab") { e.preventDefault(); ekle("  "); }
    if ((e.ctrlKey || e.metaKey) && e.key === "s") { e.preventDefault(); kaydet(); }
    if ((e.ctrlKey || e.metaKey) && e.key === "b") { e.preventDefault(); sar(BT + "!", BT + "!"); }
    if ((e.ctrlKey || e.metaKey) && e.key === "i") { e.preventDefault(); sar(BT + "*", BT + "*"); }
  });
  ED.guncelle();

  async function kaydet() {
    const govde = {
      id: veri.id, tur: $("#fTur").value, baslik: $("#fB").value, klasor: $("#fK").value,
      dosya: $("#fD").value, tarih: $("#fT").value, durum: $("#fS").value, menude: $("#fM").checked, onbellek: $("#fO").value, govde: $("#govde").value
    };
    try {
      const r = await api("/api/icerik", govde);
      kirli = false; await yenile();
      bildir(r.kayit.durum === "yayinda" ? "Kaydedildi ve yayında" + (r.yeni ? " (yeni sayfa ~1 dk içinde açılır)" : "") : "Taslak kaydedildi");
      sekme(r.kayit.tur + "/" + r.kayit.id);
    } catch (e) { hataYakala(e); }
  }
  $("#kaydet").onclick = kaydet;
  $("#geri").onclick = () => { if (kirli && !confirm("Kaydedilmemiş değişiklikler gider. Emin misin?")) return; kirli = false; sekme(tur === "yazi" ? "yazilar" : "sayfalar"); };
  if (!yeni) {
    $("#sil").onclick = async () => {
      if (!confirm(`"${veri.baslik}" silinsin mi? (yedeği cms/yedek'te kalır)`)) return;
      try { await api("/api/icerik/" + veri.id, undefined, "DELETE"); kirli = false; await yenile(); bildir("Silindi"); sekme(tur === "yazi" ? "yazilar" : "sayfalar"); } catch (e) { hataYakala(e); }
    };
    if ($("#tam")) $("#tam").onclick = () => tamOnizle(veri.yol);
    $("#surum").onclick = () => modal(`<h2>Önceki sürümler</h2><div class="liste">${veri.surumler.map(s => `<div class="oge" data-s="${s}"><div class="b"><b>${s.slice(6, 8)}.${s.slice(4, 6)}.${s.slice(0, 4)} ${s.slice(9, 11)}:${s.slice(11, 13)}</b></div><button class="ince">Editöre al</button></div>`).join("") || "Kayıt yok."}</div>
      <div class="ipucu">Editöre alınan sürüm Kaydet'e basınca yayınlanır.</div>`, k => {
      $$(".oge", k).forEach(o => o.onclick = async () => {
        const s = await api(`/api/surum/${veri.id}/${o.dataset.s}`);
        $("#govde").value = s.govde || ""; if (s.baslik) $("#fB").value = s.baslik; modalKapat(); degisti(); bildir("Sürüm editöre alındı");
      });
    });
  }
}

function sigdir(el) {
  const W = (D.ayarlar.genislik || 38) + 2;
  el.style.fontSize = Math.max(8, Math.min(13, el.clientWidth / (W * 0.62))) + "px";
}
async function tamOnizle(yol) {
  try {
    const r = await api("/api/onizle", { yol });
    modal(`<div class="ust"><h2 style="font-family:var(--mono);font-size:14px">:/page/${esc(yol)}.mu</h2><button class="ince" onclick="modalKapat()">Kapat</button></div>
      <div class="telefon" style="position:static"><div class="ekran">${micron(r.metin.replace(/^#!.*\n/gm, ""))}</div></div>
      <div class="ipucu">Sunucudaki gerçek çıktı (durum satırları önizlemede "?" olabilir).</div>`, k => sigdir($(".ekran", k)));
  } catch (e) { hataYakala(e); }
}

/* ---------------- ana sayfa & menü ---------------- */
function anaSekme() {
  const a = D.ayarlar;
  let menu = JSON.parse(JSON.stringify(a.menu || []));
  $("#icerik").innerHTML = `
  <div class="ust"><h2>Ana sayfa</h2><div class="satir dar" style="flex:0;flex-wrap:nowrap"><button id="onz" class="ince">Gerçek sayfa</button><button class="ana" id="kay">Kaydet</button></div></div>
  <div class="kart">
    <div class="satir">
      <div><label>Başlık kutusu</label><input id="aB" value="${esc(a.baslik)}"></div>
      <div><label>Alt başlık</label><input id="aA" value="${esc(a.alt_baslik)}"></div>
      <div><label>Frekans satırı</label><input id="aF" value="${esc(a.frekans)}"></div>
    </div>
    <div class="satir">
      <div><label>Son yazı sayısı</label><input type="number" id="aN" value="${a.son_yazi}" min="0" max="20"></div>
      <div style="flex-basis:100%"><label>Ziyaret sayacı</label><div class="sayac"><input type="number" id="aS" value="${D.sayac ?? 0}" min="0"><button id="aSk">Ayarla</button><button class="tehlike" id="aS0">Sıfırla</button></div></div>
      <div class="dar"><div class="secenek"><input type="checkbox" id="aD" ${a.durum_goster ? "checked" : ""}><span>SYS durum satırları</span></div></div>
      <div class="dar"><div class="secenek"><input type="checkbox" id="aR" ${a.menu_aralik ? "checked" : ""}><span>Linkler arası boşluk (dokunması kolay)</span></div></div>
    </div>
  </div>
  <div class="kart"><div class="ust"><h2 style="font-size:15px">Menü</h2><button id="mEkle" class="ince">+ Öğe</button></div><div id="menuL"></div>
    <datalist id="hedefL">${tumSayfalar().map(h => `<option value="${esc(h)}">`).join("")}</datalist>
    <div class="ipucu">Sırayı ⠿ ile sürükle. Adı istediğin gibi yaz, sayfayı listeden seç.</div></div>
  <div class="kart"><label>Menü üstü metin (micron, isteğe bağlı)</label><textarea id="aU" rows="4">${esc(a.ust_metin)}</textarea>
    <label>Alt bilgi (her sayfanın en altı)</label><textarea id="aL" rows="3">${esc(a.alt_metin)}</textarea></div>`;
  const secenekler = () => {
    const l = D.dizin.filter(x => x.durum === "yayinda").map(x => [":/page/" + x.yol + ".mu", x.baslik]);
    const ozel = [[":/page/" + (D.ayarlar.yazilar_yol || "yazilar") + ".mu", "Tüm Yazılar"], [":/page/" + (D.ayarlar.defter_yol || "defter") + ".mu", "Ziyaretçi Defteri"]];
    const eski = D.dosyalar.filter(f => !f.cms && f.yol.endsWith(".mu") && !/\.(yedek|logolu|bak|eski)/.test(f.yol) && f.yol !== "index.mu").map(f => [":/page/" + f.yol, f.yol.replace(/\.mu$/, "")]);
    return [...ozel, ...l, ...eski];
  };
  const hedefSec = h => {
    const l = secenekler(), var_ = l.some(x => x[0] === h);
    return `<select class="h${var_ ? "" : " kayip"}">${var_ ? "" : `<option value="${esc(h)}" selected>⚠ ${esc(h.replace(":/page/", "") || "sayfa seç")} (yok)</option>`}${l.map(x => `<option value="${esc(x[0])}"${x[0] === h ? " selected" : ""}>${esc(x[1])}</option>`).join("")}</select>`;
  };
  const ciz = () => {
    $("#menuL").innerHTML = menu.map((m, i) => `<div class="menu-sat" data-i="${i}">
      <span class="tut" title="Sürükle">⠿</span>
      <div class="alanlar"><input class="e" value="${esc(m.etiket)}" placeholder="Görünen ad">${hedefSec(m.hedef)}</div>
      <button class="ince sil" title="Kaldır">✕</button></div>`).join("") || '<div class="ipucu">Menü boş.</div>';
    $$(".menu-sat").forEach(r => {
      const i = +r.dataset.i;
      $(".e", r).oninput = e => menu[i].etiket = e.target.value;
      $(".h", r).onchange = e => { menu[i].hedef = e.target.value; if (!menu[i].etiket) { menu[i].etiket = e.target.selectedOptions[0].text; } ciz(); };
      $(".sil", r).onclick = () => { menu.splice(i, 1); ciz(); };
      $(".tut", r).addEventListener("pointerdown", e => surukle(e, r));
    });
  };
  const surukle = (e, r) => {
    e.preventDefault();
    const kap = $("#menuL"); r.classList.add("tasiniyor");
    const tut = document;  // satır DOM'da yer değiştirince pointer capture düşüyor, belgeyi dinle
    const hareket = ev => {
      const alt = [...kap.querySelectorAll(".menu-sat:not(.tasiniyor)")].find(x => { const b = x.getBoundingClientRect(); return ev.clientY < b.top + b.height / 2; });
      alt ? kap.insertBefore(r, alt) : kap.appendChild(r);
    };
    const birak = () => {
      tut.removeEventListener("pointermove", hareket); tut.removeEventListener("pointerup", birak); tut.removeEventListener("pointercancel", birak);
      r.classList.remove("tasiniyor");
      menu = [...kap.querySelectorAll(".menu-sat")].map(x => menu[+x.dataset.i]); ciz();
    };
    tut.addEventListener("pointermove", hareket); tut.addEventListener("pointerup", birak); tut.addEventListener("pointercancel", birak);
  };
  ciz();
  $("#mEkle").onclick = () => { const l = secenekler().find(x => !menu.some(m => m.hedef === x[0])); menu.push({ etiket: l ? l[1] : "", hedef: l ? l[0] : "" }); ciz(); };
  $("#kay").onclick = async () => {
    try {
      await api("/api/ayarlar", { baslik: $("#aB").value, alt_baslik: $("#aA").value, frekans: $("#aF").value, son_yazi: $("#aN").value, durum_goster: $("#aD").checked, menu_aralik: $("#aR").checked, menu, ust_metin: $("#aU").value, alt_metin: $("#aL").value });
      await yenile(); bildir("Ana sayfa kaydedildi");
    } catch (e) { hataYakala(e); }
  };
  $("#onz").onclick = () => tamOnizle("index");
  const sayac = async n => { try { const r = await api("/api/sayac", { deger: n }); D.sayac = r.sayac; $("#aS").value = r.sayac; bildir("Sayaç: #" + r.sayac); } catch (e) { hataYakala(e); } };
  $("#aSk").onclick = () => sayac($("#aS").value);
  $("#aS0").onclick = () => confirm("Ziyaret sayacı sıfırlansın mı?") && sayac(0);
}

/* ---------------- acil ---------------- */
function acilSekme() {
  const ac = D.ayarlar.acil || {}, acik = D.acil_acik;
  $("#icerik").innerHTML = `
  <div class="ust"><h2>Acil durum yayını</h2></div>
  <div class="kart ${acik ? "acil-on" : ""}">
    <div style="font-family:var(--mono);margin-bottom:8px">Durum: <b style="color:${acik ? "var(--kirmizi)" : "var(--soluk)"}">${acik ? "YAYINDA" : "kapalı"}</b>${acik && ac.zaman ? " · " + new Date(ac.zaman * 1000).toLocaleString("tr-TR") + (D.acil_bitis ? " → " + new Date(D.acil_bitis * 1000).toLocaleString("tr-TR") : " · süresiz") : ""}</div>
    <label>Seviye</label><select id="cS"><option value="bilgi">Duyuru (mavi)</option><option value="uyari">Uyarı (turuncu)</option><option value="acil">ACİL (kırmızı)</option></select>
    <label>Metin</label><textarea id="cM" rows="5" maxlength="1000" placeholder="ör. Elektrik kesintisi bekleniyor. Toplanma alanı: …">${esc(ac.metin)}</textarea>
    <label>Ne kadar kalsın</label><select id="cZ"><option value="6">6 saat</option><option value="24" selected>1 gün</option><option value="72">3 gün</option><option value="168">1 hafta</option><option value="0">Süresiz (elle kaldırılana kadar)</option></select>
    <div class="secenek"><input type="checkbox" id="cH" ${ac.her_sayfa !== false ? "checked" : ""}><span>Her sayfanın tepesinde göster (yoksa yalnız ana sayfa)</span></div>
    <div class="satir" style="margin-top:14px"><button class="ana" id="cY">${acik ? "Güncelle" : "Yayınla"}</button>${acik ? '<button class="tehlike" id="cK">Yayını kaldır</button>' : ""}</div>
    <div class="ipucu">Ana sayfa önbelleğe alınmadığı için açan herkes hemen görür. Diğer sayfalar telefondaki önbellek süresi dolunca görünür.</div>
  </div>
  <div class="kart"><label>Önizleme</label><div class="telefon" style="min-height:0;position:static"><div class="ekran" id="cO"></div></div></div>`;
  $("#cS").value = ac.seviye || "acil";
  const renk = { bilgi: ["06a", "fff", "DUYURU"], uyari: ["f80", "000", "UYARI"], acil: ["d00", "fff", "ACİL DUYURU"] };
  const onz = () => {
    const [bg, fg, ad] = renk[$("#cS").value];
    const yc = { bilgi: "6bf", uyari: "fb4", acil: "f66" }[$("#cS").value];
    const sat = [BT + "c" + BT + "B" + bg + BT + "F" + fg + BT + "! ⚠ " + ad + " " + BT + "!" + BT + "b" + BT + "f"];
    $("#cM").value.replace(/`/g, "'").split("\n").forEach(p => sat.push(BT + "F" + yc + p + BT + "f"));
    $("#cO").innerHTML = micron(sat.join("\n"));
  };
  ["#cS", "#cM"].forEach(s => $(s).addEventListener("input", onz)); onz();
  const gonder = async aktif => {
    if (aktif && !$("#cM").value.trim()) return bildir("Metin boş", true);
    try { await api("/api/ayarlar", { acil: { aktif, seviye: $("#cS").value, metin: $("#cM").value, her_sayfa: $("#cH").checked, saat: $("#cZ").value } }); await yenile(); bildir(aktif ? "Acil yayın açık" : "Yayın kaldırıldı"); acilSekme(); } catch (e) { hataYakala(e); }
  };
  $("#cY").onclick = () => gonder(true);
  if ($("#cK")) $("#cK").onclick = () => confirm("Yayın kaldırılsın mı?") && gonder(false);
}

/* ---------------- defter ---------------- */
async function defterSekme() {
  const l = await api("/api/defter").catch(hataYakala) || [];
  $("#icerik").innerHTML = `<div class="ust"><h2>Ziyaretçi defteri <small class="rozet">${l.length}</small></h2><button class="ince" id="dO">Gerçek sayfa</button></div>
    <div class="kart defter">${l.map((k, i) => `<div class="not" data-i="${i}"><div class="b"><b>${esc(k.i)}</b> <small>${esc(k.t)}${k.k ? " · " + esc(k.k.slice(0, 8)) : ""}</small><div>${esc(k.m)}</div></div><button class="ince tehlike">Sil</button></div>`).join("") || '<div class="ipucu">Henüz not yok.</div>'}</div>`;
  $$(".not").forEach(n => $("button", n).onclick = async () => {
    const k = l[+n.dataset.i]; if (!confirm("Not silinsin mi?")) return;
    try { await api("/api/defter/sil", { i: k.i, m: k.m, t: k.t }); bildir("Silindi"); defterSekme(); } catch (e) { hataYakala(e); }
  });
  $("#dO").onclick = () => tamOnizle(D.ayarlar.defter_yol || "defter");
}

/* ---------------- paketler ---------------- */
function mb(n) { return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }
let pTimer;
async function paketSekme() {
  clearTimeout(pTimer);
  const p = await api("/api/paketler").catch(hataYakala); if (!p) return;
  if (location.hash.slice(1) !== "paketler") return;
  const a = D.ayarlar, c = p.calisiyor;
  $("#icerik").innerHTML = `<div class="ust"><h2>Paketler <small class="rozet">${mb(p.toplam)}</small></h2>
    <div class="pkb"><button class="ince" id="pE">+ Ekle</button><button class="ana" id="pK" ${c.durum ? "disabled" : ""}>${c.durum ? "İndiriliyor…" : "↻ Kontrol et"}</button></div></div>
  ${c.durum ? `<div class="kart ipucu" style="margin-top:0">⏳ ${esc(c.simdi)}</div>` : ""}
  <div class="kart"><div class="satir">
    <div><label>Otomatik kontrol (saatte bir)</label><input type="number" id="pA" min="1" max="720" value="${a.paket_aralik ?? 24}"></div>
    <div><label>LoRa indirme izni (saat)</label><input type="number" id="pL" min="1" max="24" value="${a.paket_izin_saat ?? 3}"></div>
    <div class="dar"><button class="ince" id="pAK">Kaydet</button></div></div>
    <div class="ipucu">Son kontrol: ${p.son ? new Date(p.son * 1000).toLocaleString("tr-TR") : "henüz yok"} · Herkese açık indirme sayfası: <a href="/indir" target="_blank">/indir</a> · Node'da: <code>paket.mu</code> ve <code>kurulum.mu</code> · Node'dan indirme: Wi-Fi/TCP'den serbest, LoRa'dan sadece yönetim sayfasında şifreyle</div></div>
  ${p.linux ? `<div class="kart pklx"><div class="pkb"><div><b>🐧 Linux kurulum paketi</b> <span class="rozet yayin">${esc(p.linux.surum || "")}</span></div></div>
    ${(p.linux.dosyalar || []).map(x => `<div class="pdos"><a href="/paket/linux/${encodeURIComponent(x.ad)}">${esc(x.ad)}</a><small>${mb(x.boyut)}</small></div>`).join("")}
    <div class="ipucu">rns + lxmf + nomadnet ve bağımlılıkları, kurulum betiğiyle. Rehber: <a href="/indir#linux" target="_blank">/indir</a> · node'da <code>kurulum.mu</code></div></div>` : ""}
  ${p.kaynaklar.filter(k => k.grup !== "linux").map(k => `<div class="kart pk ${k.acik ? "" : "kapali"}" data-id="${esc(k.id)}">
    <div class="pkb"><div><b>${esc(k.ad)}</b> <small class="rozet">${({ github: "GitHub", pypi: "PyPI", osmand: "OsmAnd", "osmand-harita": "OsmAnd" })[k.tur] || k.tur}</small>
      ${k.surum ? `<span class="rozet yayin">${esc(k.surum)}${k.beta && !String(k.surum).toLowerCase().includes("beta") ? " beta" : ""}</span>` : ""} <small style="color:var(--soluk)">${esc(k.tarih || "")}</small></div>
      <div class="sag"><label class="kucuk"><input type="checkbox" class="pAc" ${k.acik ? "checked" : ""}> açık</label><button class="ince pD">Düzenle</button></div></div>
    ${k.hata ? `<div class="hata">${esc(k.hata)}</div>` : ""}
    ${(k.dosyalar || []).map(x => `<div class="pdos"><a href="/paket/${encodeURIComponent(k.id)}/${encodeURIComponent(x.ad)}">${esc(x.ad)}</a><small>${mb(x.boyut)}</small></div>`).join("") || (k.acik ? '<div class="ipucu">Henüz indirilmedi.</div>' : "")}
  </div>`).join("")}
  ${(p.zim || []).length ? `<div class="kart"><div class="pkb"><div><b>📚 Kiwix içerikleri</b> <small class="rozet">wiki.afo</small></div></div>
    ${p.zim.map(x => `<div class="pdos"><a href="/zim/${encodeURIComponent(x.ad)}">${esc(x.baslik)}</a><small>${mb(x.boyut)} · ${esc(x.tarih)}</small></div>`).join("")}
    <div class="ipucu">Sunucudaki Kiwix dosyaları (haftalık <code>kiwix-guncelle</code>). Sadece Wi-Fi'den, <a href="/indir#kiwix" target="_blank">/indir</a> sayfasında.</div></div>` : ""}
  <details class="kart"><summary>Linux paketinin bağımlılıkları (${p.kaynaklar.filter(k => k.grup === "linux").length})</summary>
    ${p.kaynaklar.filter(k => k.grup === "linux").map(k => `<div class="pdos"><span>${esc(k.ad)} ${esc(k.surum || "")}</span><small>${(k.dosyalar || []).map(x => mb(x.boyut)).join(", ") || (k.hata ? "hata" : "—")}</small></div>`).join("")}</details>`;
  $("#pK").onclick = async () => { try { await api("/api/paketler/kontrol", {}); setTimeout(paketSekme, 800); } catch (e) { hataYakala(e); } };
  $("#pAK").onclick = async () => {
    try { await api("/api/ayarlar", { paket_aralik: +$("#pA").value, paket_izin_saat: +$("#pL").value }); await yenile(); bildir("Kaydedildi"); paketSekme(); } catch (e) { hataYakala(e); }
  };
  $("#pE").onclick = () => paketDuzenle({ tur: "github", acik: true });
  $$(".pk").forEach(el => {
    const k = p.kaynaklar.find(x => x.id === el.dataset.id);
    $(".pD", el).onclick = () => paketDuzenle(k);
    $(".pAc", el).onchange = async e => { try { await api("/api/paketler/kaynak", { ...k, acik: e.target.checked }); bildir(e.target.checked ? "Açıldı, sonraki kontrolde iner" : "Kapatıldı, dosyaları kontrolde silinir"); paketSekme(); } catch (er) { hataYakala(er); } };
  });
  if (c.durum) pTimer = setTimeout(paketSekme, 2500);
}
function paketDuzenle(k) {
  modal(`<h2>${k.id ? "Paketi düzenle" : "Paket ekle"}</h2>
    <label>Ad</label><input id="mAd" value="${esc(k.ad || "")}" placeholder="ör. Sideband">
    <div class="satir"><div class="dar"><label>Kaynak</label><select id="mT"><option value="github">GitHub</option><option value="pypi">PyPI</option><option value="osmand">OsmAnd uygulaması</option><option value="osmand-harita">OsmAnd haritası</option></select></div>
    <div><label id="mRL">GitHub deposu</label><input id="mR" value="${esc(k.repo || "")}" placeholder="kullanıcı/depo"></div></div>
    <label>Hangi dosyalar? <small>(boş = hepsi; ör. <code>arm64.*\\.apk$</code> veya <code>\\.exe$</code>)</small></label><input id="mF" value="${esc(k.filtre || "")}">
    <label class="kucuk"><input type="checkbox" id="mB" ${k.beta ? "checked" : ""}> Beta sürümleri de al</label>
    <div class="satir" style="margin-top:12px">${k.id ? '<button class="ince tehlike dar" id="mS">Sil</button>' : ""}<span></span><button class="ince dar" onclick="modalKapat()">Vazgeç</button><button class="ana dar" id="mK">Kaydet</button></div>`, m => {
    $("#mT", m).value = k.tur || "github";
    const tt = () => { const t = $("#mT", m).value, g = t === "github", o = t.startsWith("osmand"); $("#mRL", m).textContent = g ? "GitHub deposu" : "PyPI paket adı"; $("#mR", m).placeholder = g ? "kullanıcı/depo" : "ör. rns"; $("#mR", m).parentElement.style.display = o ? "none" : ""; $("#mB", m).parentElement.style.display = g ? "" : "none";
      if (t === "osmand-harita" && !$("#mF", m).value) $("#mF", m).value = "^Turkey_"; };
    $("#mT", m).onchange = tt; tt();
    $("#mK", m).onclick = async () => {
      try {
        await api("/api/paketler/kaynak", { id: k.id, ad: $("#mAd", m).value, tur: $("#mT", m).value, repo: $("#mR", m).value, filtre: $("#mF", m).value, beta: $("#mB", m).checked, acik: k.acik ?? true });
        modalKapat(); bildir("Kaydedildi · ↻ ile hemen indir"); paketSekme();
      } catch (e) { hataYakala(e); }
    };
    const s = $("#mS", m);
    if (s) s.onclick = async () => { if (!confirm(k.ad + " ve dosyaları silinsin mi?")) return; try { await api("/api/paketler/kaynak/" + encodeURIComponent(k.id), undefined, "DELETE"); modalKapat(); bildir("Silindi"); paketSekme(); } catch (e) { hataYakala(e); } };
  });
}

/* ---------------- dosyalar ---------------- */
function dosyaSekme() {
  const menuH = (D.ayarlar.menu || []).map(m => m.hedef);
  const cop = /\.(yedek|logolu|bak|eski|orig)$|~$/;
  $("#icerik").innerHTML = `<div class="ust"><h2>Diğer sayfalar</h2></div>
  <div class="kart"><div class="ipucu" style="margin:0 0 8px"><b>Hazır modüller</b> (hava, piyasa, deprem, haber…) panelle birlikte güncellenir; menüye ekleyip çıkarabilirsin. Diğer elle yazılmış betikleri kaldırabilirsin. Kaldırılan dosya silinmez, yedeğe taşınır. <span class="rozet taslak">yedek</span> olanları kaldır.</div>
  <div class="dosyalar">${D.dosyalar.filter(f => !f.cms && !f.yol.startsWith("medya/")).map(f => {
    const h = ":/page/" + f.yol; const mu = f.yol.endsWith(".mu");
    return `<div class="dsat" data-y="${esc(f.yol)}"><div class="dad"><span class="m">${esc(f.yol)}</span>
        <div class="rozetler"><span class="rozet ${f.cms || f.modul ? "yayin" : "harici"}">${f.cms ? "CMS" : f.modul ? "hazır modül" : (f.calisir ? "betik" : "dosya")}</span>${menuH.includes(h) ? ' <span class="rozet">menüde</span>' : ""}${cop.test(f.yol) ? ' <span class="rozet taslak">yedek</span>' : ""} <small>${kb(f.boyut)}</small></div></div>
      <div class="dbtn">${mu ? '<button class="ince bak">Bak</button>' : ""}${mu && f.yol !== "index.mu" && !menuH.includes(h) ? '<button class="ince ekle">Menüye</button>' : ""}${f.cms || f.modul ? "" : '<button class="ince tehlike kaldir">Kaldır</button>'}</div></div>`;
  }).join("")}</div></div>`;
  $$(".dsat[data-y]").forEach(r => {
    const y = r.dataset.y, f = D.dosyalar.find(d => d.yol === y);
    const bak = $(".bak", r), ek = $(".ekle", r), kal = $(".kaldir", r);
    if (bak) bak.onclick = async () => {
      if (f.cms || !f.calisir) return tamOnizle(y.replace(/\.mu$/, ""));
      const t = await api("/api/dosya/oku?yol=" + encodeURIComponent(y)).catch(hataYakala);
      if (t) modal(`<div class="ust"><h2 style="font-size:14px;font-family:var(--mono)">${esc(y)}</h2><button class="ince" onclick="modalKapat()">Kapat</button></div><div class="ipucu">Betik (sunucuda çalışır), kaynağı:</div><pre style="white-space:pre-wrap;font-size:12px">${esc(t.metin)}</pre>`);
    };
    if (ek) ek.onclick = async () => {
      const ad = prompt("Menüde görünecek ad:", y.replace(/\.mu$/, "")); if (!ad) return;
      try { await api("/api/ayarlar", { menu: [...D.ayarlar.menu, { etiket: ad, hedef: ":/page/" + y }] }); await yenile(); bildir("Menüye eklendi"); dosyaSekme(); } catch (e) { hataYakala(e); }
    };
    if (kal) kal.onclick = async () => {
      if (!confirm(`${y} yayından kaldırılsın mı? (yedeklenir, menüden de çıkar)`)) return;
      try { await api("/api/dosya/kaldir", { yol: y }); await yenile(); bildir("Kaldırıldı"); dosyaSekme(); } catch (e) { hataYakala(e); }
    };
  });
}

/* ---------------- ayarlar ---------------- */
function ayarSekme() {
  const a = D.ayarlar;
  $("#icerik").innerHTML = `<div class="ust"><h2>Ayarlar</h2><button class="ana" id="kay">Kaydet</button></div>
  <div class="kart">
    <div class="satir">
      <div><label>Satır uzunluğu (karakter)</label><input type="number" id="sW" value="${a.genislik}" min="28" max="80"></div>
    </div>
    <label>Renk teması</label>
    <div class="temalar">${Object.keys(TEMA).map(k => `<button type="button" class="tema ${a.tema === k ? "secili" : ""}" data-t="${k}"><div class="telefon"><div class="ekran">${temaOrnek(k)}</div></div><span>${TEMA[k].ad}</span></button>`).join("")}</div>
    <div class="ipucu">Tema CMS sayfalarına (ana sayfa, yazılar, defter) uygulanır. Hava, piyasa gibi eski betik sayfalar kendi renklerini kullanır.</div>
    <div class="ipucu">Columba uzun satırları alta kaydırmıyor; yazılardaki uzun satırlar bu uzunlukta bölünür. Telefon için 38 iyi.</div>
    <div class="satir">
      <div><label>Yazılar listesi dosyası</label><input id="sA" value="${esc(a.yazilar_yol)}"></div>
      <div><label>Ziyaretçi defteri dosyası</label><input id="sD" value="${esc(a.defter_yol)}"></div>
    </div>
    <div class="satir">
      <div><label>Defterde tutulacak not</label><input type="number" id="sL" value="${a.defter_limit}"></div>
      <div><label>Aynı kişi için bekleme (sn)</label><input type="number" id="sR" value="${a.defter_aralik}"></div>
    </div>
  </div>
  <div class="kart"><h2 style="font-size:15px">Otomatik yenileme</h2>
    <div class="satir">
      <div class="dar"><div class="secenek"><input type="checkbox" id="cO" ${a.canli_ozellik ?? true ? "checked" : ""}><span>Sayfalarda aç/kapat düğmesi olsun</span></div></div>
      <div class="dar"><div class="secenek"><input type="checkbox" id="cV" ${a.canli_varsayilan ? "checked" : ""}><span>Varsayılan açık</span></div></div>
      <div><label>Yenileme aralığı (dakika)</label><input type="number" id="cD" min="1" max="1440" value="${a.canli_dk ?? 60}"></div>
      <div><label>Telefon ekranı (karakter)</label><input type="number" id="cE" min="30" max="120" value="${a.ekran_genislik ?? 50}"></div>
    </div>
    <div class="ipucu">Açıkken sayfa telefonda bu aralıkla kendini yeniler; her telefon kendi açtığı andan sayar. "Varsayılan açık" seçilirse ziyaretçi kapatmadıkça her sayfa yenilenir (LoRa'da her açılış iki istek olur). Yönetim, defter, paketler ve kurulum hariç. Columba yenilenen bölümde ortalamayı yapmıyor; ortalı satırlar "Telefon ekranı" genişliğine göre boşlukla ortalanır (Columba'da tam ekran ≈ 50).</div>
  </div>
  <div class="kart"><h2 style="font-size:15px">Node yönetim sayfası (LoRa'dan yönetim)</h2>
    <div class="ipucu" style="margin-top:4px">Columba'dan <code>:/page/${esc(a.yonetim_yol || "yonetim")}.mu</code> adresiyle açılır, menüde görünmez. İnternet ve Wi-Fi olmadan acil yayın, hızlı yazı ve defter yönetimi. Durum: <b>${D.yonetim_acik ? "AÇIK" : "kapalı"}</b></div>
    <div class="satir">
      <div><label>Sayfa dosya adı</label><input id="yY" value="${esc(a.yonetim_yol || "yonetim")}"></div>
      <div><label>${D.yonetim_acik ? "Yeni yönetim şifresi" : "Yönetim şifresi (en az 8)"}</label><input type="password" id="yS" autocomplete="new-password"></div>
    </div>
    <div class="satir" style="margin-top:12px"><button id="yK">${D.yonetim_acik ? "Şifreyi değiştir" : "Aç ve şifreyi kaydet"}</button>${D.yonetim_acik ? '<button class="tehlike" id="yX">Kapat</button>' : ""}</div>
    <div class="ipucu">Panel şifresinden ayrı tutmak iyi olur; telefonda kolay yazılan ama tahmin edilmeyen bir şifre seç. 5 hatalı denemede 10 dk kilitlenir.</div>
  </div>
  <div class="kart"><h2 style="font-size:15px">Panel şifresi</h2>
    <label>Mevcut şifre</label><input type="password" id="pE" autocomplete="current-password">
    <div class="satir">
      <div><label>Yeni şifre (en az 8)</label><input type="password" id="pY" autocomplete="new-password"></div>
      <div><label>Yeni şifre tekrar</label><input type="password" id="pY2" autocomplete="new-password"></div>
    </div>
    <div class="satir" style="margin-top:12px"><button id="pK">Şifreyi değiştir</button></div>
    <div class="ipucu">Unutursan sunucuda <code>rm ~/.nomadnetwork/storage/cms/panel-sifre.json</code> → ilk şifre (<code>.env</code>) geri gelir.</div>
  </div>`;
  $("#yK").onclick = async () => {
    try {
      if ($("#yY").value !== (a.yonetim_yol || "yonetim")) await api("/api/ayarlar", { yonetim_yol: $("#yY").value });
      if ($("#yS").value) await api("/api/yonetim-sifre", { yeni: $("#yS").value });
      await yenile(); bildir("Yönetim sayfası ayarlandı"); ayarSekme();
    } catch (e) { hataYakala(e); }
  };
  if ($("#yX")) $("#yX").onclick = async () => {
    if (!confirm("Yönetim sayfası kapatılsın mı?")) return;
    try { await api("/api/yonetim-sifre", { kapat: true }); await yenile(); bildir("Kapatıldı"); ayarSekme(); } catch (e) { hataYakala(e); }
  };
  $("#pK").onclick = async () => {
    try {
      await api("/api/sifre", { eski: $("#pE").value, yeni: $("#pY").value, yeni2: $("#pY2").value });
      ["#pE", "#pY", "#pY2"].forEach(x => $(x).value = ""); bildir("Şifre değişti");
    } catch (e) { hataYakala(e); }
  };
  let tema = a.tema;
  $$(".tema").forEach(b => b.onclick = () => { tema = b.dataset.t; $$(".tema").forEach(x => x.classList.toggle("secili", x === b)); });
  $("#kay").onclick = async () => {
    try {
      await api("/api/ayarlar", { tema, genislik: $("#sW").value, yazilar_yol: $("#sA").value, defter_yol: $("#sD").value, defter_limit: $("#sL").value, defter_aralik: $("#sR").value, canli_ozellik: $("#cO").checked, canli_varsayilan: $("#cV").checked, canli_dk: $("#cD").value, ekran_genislik: $("#cE").value });
      await yenile(); bildir("Ayarlar kaydedildi"); ayarSekme();
    } catch (e) { hataYakala(e); }
  };
}

const SEKME = {
  yazilar: id => id ? editor({ id }) : liste("yazi"),
  yazi: id => id ? editor({ id }) : liste("yazi"),
  sayfalar: id => id ? editor({ id }) : liste("sayfa"),
  sayfa: id => id ? editor({ id }) : liste("sayfa"),
  ana: anaSekme, acil: acilSekme, defter: defterSekme, paketler: paketSekme, dosyalar: dosyaSekme, ayarlar: ayarSekme,
};
window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (!$("#uyg").classList.contains("gizli")) sekme(h || "yazilar"); });
basla();
