// Uyarılar sayfası: yangın krokisi telefonun baktığı yöne göre döner (yukarısı = baktığın yön).
(() => {
  const kroki = document.getElementById("kroki"), dugme = document.getElementById("pusula"), not = document.getElementById("pusula-not");
  if (!kroki || !dugme) return;
  const don = kroki.querySelector("#don"), yazilar = [...don.querySelectorAll("text")], oklar = [...document.querySelectorAll(".ok")];
  const RAD = Math.PI / 180, SAPMA = 5.5;       // Uşak'ta pusula gerçek kuzeyin ~5,5° doğusunu gösterir
  let acik = true, hedef = null, su = 0, calisiyor = false;

  // Telefon yatıkken üst kenarının, dikken arka kamerasının baktığı yön (kuzeyden saat yönünde derece)
  function yon(o) {
    if (typeof o.webkitCompassHeading === "number") return o.webkitCompassHeading + ekran();
    if (o.alpha === null || !(o.absolute || o.type === "deviceorientationabsolute")) return null;
    const [a, b, g] = [o.alpha, o.beta || 0, o.gamma || 0].map(x => x * RAD), s = Math.sin, c = Math.cos, e = ekran() * RAD;
    const x = s(e), y = c(e);
    const dogu = (c(a) * c(g) - s(a) * s(b) * s(g)) * x - c(b) * s(a) * y - (c(a) * s(g) + c(g) * s(a) * s(b));
    const kuzey = (c(g) * s(a) + c(a) * s(b) * s(g)) * x + c(a) * c(b) * y - (s(a) * s(g) - c(a) * c(g) * s(b));
    return Math.atan2(dogu, kuzey) / RAD + SAPMA;
  }
  const ekran = () => (screen.orientation && screen.orientation.angle) || 0;

  function ciz(h) {
    don.setAttribute("transform", `rotate(${-h} 150 150)`);
    for (const t of yazilar) t.setAttribute("transform", `rotate(${h} ${t.dataset.x} ${t.dataset.y})`);
    for (const o of oklar) o.style.transform = `rotate(${o.dataset.aci - h}deg)`;
  }
  function kare() {
    const h = acik && hedef !== null ? hedef : 0, fark = ((h - su) % 360 + 540) % 360 - 180;
    if (Math.abs(fark) < 0.3) { su = h; calisiyor = false; } else su += fark * 0.18;
    ciz(su);
    if (calisiyor) requestAnimationFrame(kare);
  }
  function oynat() { if (!calisiyor) { calisiyor = true; requestAnimationFrame(kare); } }
  function durum() {
    const donuyor = acik && hedef !== null;
    kroki.classList.toggle("acik", donuyor);
    oklar.forEach(o => { o.hidden = !donuyor; });
    dugme.hidden = false;
    dugme.textContent = donuyor ? "Kuzeye sabitle" : "Baktığım yöne çevir";
    not.hidden = !donuyor;
  }
  function geldi(o) {
    const h = yon(o);
    if (h === null || Number.isNaN(h)) return;
    const ilk = hedef === null;
    hedef = h;
    if (ilk) durum();
    if (acik) oynat();
  }
  addEventListener("ondeviceorientationabsolute" in window ? "deviceorientationabsolute" : "deviceorientation", geldi);
  // iPhone (ve isteyen tarayıcılar) düğmeye basılınca izin sorar: veri kendiliğinden gelmiyorsa düğme göster
  const izinli = typeof DeviceOrientationEvent !== "undefined" && DeviceOrientationEvent.requestPermission;
  if (izinli && navigator.maxTouchPoints > 0) setTimeout(() => { if (hedef === null) { acik = false; durum(); } }, 1500);
  dugme.onclick = async () => {
    if (hedef === null && izinli) {
      try { if (await DeviceOrientationEvent.requestPermission() === "granted") acik = true; } catch { /* izin verilmedi */ }
      return;
    }
    acik = !acik; durum(); oynat();
  };
})();
