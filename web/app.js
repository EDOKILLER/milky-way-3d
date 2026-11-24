// VIA LATTEA 3D 1.6 - pagina 3D
// © 2026 Edoardo Battistel
// Unità della scena: 1 = 100 anni luce. Centro galattico nell'origine, disco nel piano XZ,
// polo nord galattico verso +Y. Il Sole sta a R0 dal centro, sull'asse +X.
// 1.4: frecce direzionali per muoversi nella galassia, Shift + frecce per girare la vista.
// 1.5: versione portatile (chiavetta): la stessa pagina gira aperta con un doppio clic, senza server
//      e senza Internet. I dati arrivano da dati/dati.js (window.DATI), la lista sta nel browser.
import * as THREE from "three";
import { OrbitControls } from "../lib/OrbitControls.js";

const $ = (s) => document.querySelector(s);
const PORTATILE = !!window.DATI;              // aperta dalla chiavetta (file://, nessun server)
const URL_MINI = PORTATILE ? "dati/mini/" : "./mini/";
const URL_FOTO = PORTATILE ? "dati/foto/" : "./foto/";
const CHIAVE_LISTA = "via_lattea_3d_lista";
const UA = 100;                       // anni luce per unità
const COLORI = {
  "Nebulose a emissione": "#ff6b7d", "Nebulose a riflessione": "#7fd6ff", "Nebulose oscure": "#b39a7c",
  "Nebulose planetarie": "#5fe0b0", "Resti di supernova": "#ff9d4d", "Altre nebulose": "#d68cff",
  "Ammassi aperti": "#ffe27a", "Ammassi globulari": "#ffb347", "Ammassi con nebulosa": "#ff8fc8",
  "Stelle": "#ffffff", "Altro": "#b0b0b0",
};
const NOMI_COST = {
  And: "Andromeda", Ori: "Orione", UMa: "Orsa Maggiore", UMi: "Orsa Minore", Cas: "Cassiopea", Cyg: "Cigno",
  Sco: "Scorpione", Sgr: "Sagittario", Leo: "Leone", Tau: "Toro", Gem: "Gemelli", Vir: "Vergine", Lyr: "Lira",
  Aql: "Aquila", Per: "Perseo", Peg: "Pegaso", CMa: "Cane Maggiore", Cen: "Centauro", Cru: "Croce del Sud",
  Boo: "Boote", Her: "Ercole", Dra: "Drago", Aur: "Auriga", Cep: "Cefeo", Oph: "Ofiuco", Mon: "Unicorno",
  Car: "Carena", Pup: "Poppa", Vel: "Vele", Ser: "Serpente", Sct: "Scudo", Vul: "Volpetta", Sge: "Freccia",
};
let D, oggetti = [], stelle = [], R0 = 260, Z0 = 0.65, selezionato = null, lista = new Set();
let rotazione = true, seguito = null;           // oggetto che la camera segue mentre la galassia ruota

// ------------------------------------------------------------------ scena
const canvas = $("#scena");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
const scena = new THREE.Scene();
scena.background = new THREE.Color(0x03040a);
const camera = new THREE.PerspectiveCamera(50, 1, 0.05, 20000);
const controlli = new OrbitControls(camera, canvas);
controlli.enableDamping = true;
controlli.dampingFactor = 0.08;
controlli.minDistance = 0.3;
controlli.maxDistance = 4000;
controlli.zoomSpeed = 1.3;
const galassia = new THREE.Group();          // tutto ciò che ruota con la galassia
scena.add(galassia);
const luce = { value: 1 };
function dimensiona() {
  // la grandezza mostrata deve essere quella della finestra anche con lo schermo ingrandito
  // (125 %, 150 %…): altrimenti il disegno risulta più grande e i nomi non coincidono
  renderer.setSize(innerWidth, innerHeight, true);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}

// ------------------------------------------------------------------ la galassia (modello a punti)
// Forma dalle misure degli astronomi: barra lunga ~10.000 a.l. per lato inclinata di ~27°
// sulla linea Sole-centro, 4 bracci a spirale logaritmica (passo ~12°), braccio di Orione col Sole.
const PASSO = Math.tan(THREE.MathUtils.degToRad(12));
const BRACCI = [
  { nome: "Braccio del Sagittario-Carena", j: 0, peso: 0.8 },
  { nome: "Braccio di Perseo", j: 1, peso: 1.2 },
  { nome: "Braccio di Norma ed Esterno", j: 2, peso: 0.8 },
  { nome: "Braccio dello Scudo-Centauro", j: 3, peso: 1.2 },
];
// dove scrivere il nome di un braccio: nella parte densa (raggio 170-330), a un azimut
// diverso per ogni braccio, così i nomi non si sovrappongono e non coprono il Sole o il centro
function raggioEtichetta(j) {
  const obiettivo = [-2.36, 0.79, 2.36, -0.79][j];   // un braccio per quadrante, a 45° dal Sole
  let migliore = 250, scarto = Infinity;
  for (let n = -4; n <= 4; n++) {
    const phi = obiettivo + 2 * Math.PI * n;
    const r = 0.805 * R0 * Math.exp(PASSO * ((Math.PI / 2) * j - phi));
    if (r >= 140 && r <= 430 && Math.abs(r - 250) < scarto) { scarto = Math.abs(r - 250); migliore = r; }
  }
  return migliore;
}
function puntoBraccio(j, r) {        // azimut (rispetto alla direzione del Sole) del braccio j al raggio r
  const phi = (Math.PI / 2) * j - Math.log(r / (0.805 * R0)) / PASSO;
  return new THREE.Vector3(r * Math.cos(phi), 0, -r * Math.sin(phi));
}
let rnd = 12345;
const caso = () => ((rnd = (rnd * 16807) % 2147483647) / 2147483647);
const gauss = () => { let u = 0; while (u === 0) u = caso(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * caso()); };
function creaGalassia() {
  const pos = [], col = [], dim = [];
  const aggiungi = (x, y, z, c, s) => { pos.push(x, y, z); col.push(c[0], c[1], c[2]); dim.push(s); };
  const angBarra = THREE.MathUtils.degToRad(27);
  const ub = new THREE.Vector3(Math.cos(angBarra), 0, -Math.sin(angBarra));
  const vb = new THREE.Vector3(Math.sin(angBarra), 0, Math.cos(angBarra));
  // rigonfiamento e barra: stelle vecchie, gialle
  for (let i = 0; i < 26000; i++) {
    const a = gauss() * 50, b = gauss() * 18, h = gauss() * 12;
    const p = ub.clone().multiplyScalar(a).add(vb.clone().multiplyScalar(b));
    const k = 0.7 + 0.3 * caso();
    aggiungi(p.x, h, p.z, [1.0 * k, 0.82 * k, 0.55 * k], 1.6);
  }
  for (let i = 0; i < 9000; i++) {   // nucleo luminoso
    const r = Math.abs(gauss()) * 14, t = caso() * 2 * Math.PI, h = gauss() * 8;
    aggiungi(r * Math.cos(t), h, r * Math.sin(t), [1.0, 0.9, 0.7], 2.0);
  }
  // disco di fondo (scala ~10.000 a.l.)
  for (let i = 0; i < 38000; i++) {
    const r = -95 * Math.log(1 - caso() * 0.995), t = caso() * 2 * Math.PI;
    if (r > 560) continue;
    const k = 0.35 + 0.25 * caso();
    aggiungi(r * Math.cos(t), gauss() * 3.5, r * Math.sin(t), [0.95 * k, 0.9 * k, 0.85 * k], 1.3);
  }
  // bracci
  for (const br of BRACCI) {
    const n = Math.round(23000 * br.peso);
    for (let i = 0; i < n; i++) {
      const r = 95 + Math.pow(caso(), 0.8) * 440;
      const p = puntoBraccio(br.j, r);
      const lar = 9 + 0.035 * r;
      p.x += gauss() * lar; p.z += gauss() * lar;
      const regione = caso() < 0.06;                 // regioni di formazione stellare (rosa)
      const k = 0.55 + 0.45 * caso();
      const c = regione ? [1.0, 0.42, 0.62] : [0.62 * k, 0.75 * k, 1.0 * k];
      aggiungi(p.x, gauss() * 2.2, p.z, c, regione ? 2.4 : 1.6);
    }
  }
  // braccio (sperone) di Orione, dove sta il Sole
  for (let i = 0; i < 7000; i++) {
    const t = -0.32 + caso() * 0.7, r = R0 + t * 95 + gauss() * 7;
    const phi = -t * 0.55;
    const k = 0.5 + 0.4 * caso();
    aggiungi(r * Math.cos(phi), gauss() * 2, -r * Math.sin(phi), caso() < 0.05 ? [1.0, 0.45, 0.65] : [0.7 * k, 0.8 * k, 1.0 * k], 1.5);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("colore", new THREE.Float32BufferAttribute(col, 3));
  g.setAttribute("dim", new THREE.Float32BufferAttribute(dim, 1));
  const m = new THREE.ShaderMaterial({
    uniforms: { uLuce: luce, uAltezza: { value: innerHeight } },
    vertexShader: `attribute vec3 colore; attribute float dim; varying vec3 vC; uniform float uAltezza;
      void main() { vC = colore; vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = clamp(dim * uAltezza * 2.6 / -mv.z, 1.6, 10.0); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying vec3 vC; uniform float uLuce; void main() { float r = length(gl_PointCoord - 0.5);
        if (r > 0.5) discard; float a = pow(1.0 - r * 2.0, 2.0); gl_FragColor = vec4(vC * a * 0.6 * uLuce, 1.0); }`,
    blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
  });
  const punti = new THREE.Points(g, m);
  punti.frustumCulled = false;
  galassia.add(punti);
  // bagliore diffuso sotto i punti
  const cv = document.createElement("canvas");
  cv.width = cv.height = 512;
  const cx = cv.getContext("2d");
  const gr = cx.createRadialGradient(256, 256, 0, 256, 256, 256);
  gr.addColorStop(0, "rgba(255,220,170,0.55)");
  gr.addColorStop(0.12, "rgba(220,200,180,0.22)");
  gr.addColorStop(0.45, "rgba(120,140,200,0.07)");
  gr.addColorStop(1, "rgba(0,0,0,0)");
  cx.fillStyle = gr;
  cx.fillRect(0, 0, 512, 512);
  const alone = new THREE.Mesh(new THREE.PlaneGeometry(1200, 1200), new THREE.MeshBasicMaterial({
    map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }));
  alone.rotation.x = -Math.PI / 2;
  galassia.add(alone);
  return m;
}

// ------------------------------------------------------------------ posizioni degli oggetti
function posGalattica(l, b, al) {
  const L = THREE.MathUtils.degToRad(l), B = THREE.MathUtils.degToRad(b), d = al / UA;
  return new THREE.Vector3(R0 - d * Math.cos(B) * Math.cos(L), Z0 + d * Math.sin(B), -d * Math.cos(B) * Math.sin(L));
}
let puntiOggetti, puntiStelle;
function creaOggetti() {
  const crea = (lista, colore, dimPx) => {
    const pos = new Float32Array(lista.length * 3), col = new Float32Array(lista.length * 3), vis = new Float32Array(lista.length).fill(1);
    lista.forEach((o, i) => {
      pos.set([o.pos.x, o.pos.y, o.pos.z], i * 3);
      const c = new THREE.Color(colore(o));
      col.set([c.r, c.g, c.b], i * 3);
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("colore", new THREE.BufferAttribute(col, 3));
    g.setAttribute("vis", new THREE.BufferAttribute(vis, 1));
    const p = new THREE.Points(g, new THREE.ShaderMaterial({
      vertexShader: `attribute vec3 colore; attribute float vis; varying vec3 vC; varying float vV;
        void main() { vC = colore; vV = vis; gl_PointSize = ${dimPx.toFixed(1)}; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `varying vec3 vC; varying float vV; void main() { if (vV < 0.5) discard; float r = length(gl_PointCoord - 0.5);
        if (r > 0.5) discard; gl_FragColor = vec4(vC * (r < 0.25 ? 1.0 : 0.6), 1.0); }`,
      depthWrite: false, transparent: true,
    }));
    p.frustumCulled = false;
    galassia.add(p);
    return p;
  };
  puntiOggetti = crea(oggetti, (o) => COLORI[o.gruppo] || "#ccc", 6);
  puntiStelle = crea(stelle, () => "#fff6dd", 4);
}

// ------------------------------------------------------------------ oggetti speciali: Sole, centro, bracci
const SOLE = { speciale: "sole", nome: "Sole", comune: "Noi siamo qui", gruppo: "Stelle", imp: 99 };
const CENTRO = { speciale: "centro", nome: "Centro galattico", comune: "Sagittarius A*, il buco nero centrale", gruppo: "Altro", imp: 98 };
const etichetteBracci = [];

// ------------------------------------------------------------------ pin (elementi della pagina sopra il 3D)
const contPin = $("#pin");
const v3 = new THREE.Vector3();
function mondo(o) { return galassia.localToWorld(v3.copy(o.pos)).clone(); }
function schermo(p) {
  v3.copy(p).project(camera);
  if (v3.z > 1 || v3.z < -1) return null;
  return [(v3.x + 1) / 2 * innerWidth, (1 - v3.y) / 2 * innerHeight];
}
function visibile(o) {
  if (o.speciale) return true;
  if (o.stella) return $("#c_stelle").checked;
  if (!gruppiAttivi.has(o.gruppo)) return false;
  if ($("#c_misurate").checked && o.stato !== 0) return false;
  return true;
}
const gruppiAttivi = new Set(Object.keys(COLORI));
function creaPin(o) {
  const d = document.createElement("div");
  d.className = "pin" + (o.speciale ? " speciale" : "");
  const c = o.speciale === "sole" ? "#ffd36b" : o.speciale === "centro" ? "#ffb070" : o.stella ? "#fff6dd" : COLORI[o.gruppo] || "#ccc";
  d.style.setProperty("--c", c);
  const testa = o.foto ? `<img src="${URL_MINI}${encodeURIComponent(o.id)}.jpg" alt="" loading="lazy">`
    : o.speciale || o.stella ? `<span class="tondo" style="display:flex;align-items:center;justify-content:center;font-size:1.1em;background:transparent">${o.speciale === "sole" ? "☀️" : o.speciale === "centro" ? "⚫" : "✨"}</span>`
    : `<span class="tondo piccolo"></span>`;
  const nome = o.comune && !o.speciale ? o.comune.split(",")[0] : o.nome;
  d.innerHTML = `<div class="testa">${testa}<span>${o.speciale === "sole" ? "Sole · noi siamo qui" : nome}</span></div><div class="stelo"></div><div class="punta"></div>`;
  d.onclick = (e) => { e.stopPropagation(); seleziona(o); };
  d.ondblclick = (e) => { e.stopPropagation(); seleziona(o); volaA(o); };
  return d;
}
let ultimoPin = 0, mostrati = [];
// Quali pin mostrare: si sceglie 3 volte al secondo (prima i più importanti, senza sovrapporsi);
// la posizione invece si aggiorna a ogni fotogramma, così i pin seguono la galassia che ruota.
function scegliPin() {
  // pochi nomi da lontano, sempre di più avvicinandosi: il numero cresce con lo zoom
  const w = innerWidth, h = innerHeight;
  const dist = Math.max(camera.position.distanceTo(controlli.target), 0.5);
  const max = Math.round(Math.min(30, Math.max(3, parseInt($("#n_pin").value) * Math.pow(1000 / dist, 0.4))));
  // da vicino contano di più gli oggetti vicini alla camera, da lontano solo i più importanti
  const vicini = dist < 400;
  let candidati = $("#c_pin").checked ? candidatiPin : [];
  if (vicini && candidati.length) {
    candidati = candidati.map((o) => [punteggioPin(o) - 4 * Math.log10(1 + camera.position.distanceTo(mondo(o)) / dist), o])
      .sort((a, b) => b[0] - a[0]).map((x) => x[1]);
  }
  candidati = [SOLE, CENTRO, ...candidati];
  const occupati = [];
  mostrati = [];
  for (const o of candidati) {
    if (mostrati.length >= max + 2) break;
    if (!visibile(o)) continue;
    const s = schermo(mondo(o));
    if (!s || s[0] < 20 || s[1] < 60 || s[0] > w - 20 || s[1] > h) continue;
    const testo = o.speciale === "sole" ? "Sole · noi siamo qui" : o.speciale ? o.nome : (o.comune || o.nome).split(",")[0];
    const larg = 46 + 8.2 * testo.length;
    const box = [s[0] - larg / 2, s[1] - 62, s[0] + larg / 2, s[1] - 18];
    if (!o.speciale && occupati.some((b) => !(box[2] < b[0] || box[0] > b[2] || box[3] < b[1] || box[1] > b[3]))) continue;
    occupati.push(box);
    mostrati.push(o);
  }
  const usati = new Set();
  for (const o of mostrati) {
    if (!o.el) o.el = creaPin(o);
    if (!o.el.parentNode) contPin.appendChild(o.el);
    usati.add(o.el);
  }
  for (const el of [...contPin.children]) if (!usati.has(el) && el.classList.contains("pin")) el.remove();
}
// linee verticali: dal punto sul piano della galassia all'oggetto (per chi sta sopra o sotto il disco)
const lineePiano = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({
  vertexColors: true, transparent: true, opacity: 0.8, depthWrite: false }));
lineePiano.frustumCulled = false;
const piedi = new THREE.Points(new THREE.BufferGeometry(), new THREE.ShaderMaterial({
  vertexShader: `attribute vec3 colore; varying vec3 vC; void main() { vC = colore; gl_PointSize = 7.0;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `varying vec3 vC; void main() { float r = length(gl_PointCoord - 0.5); if (r > 0.5 || r < 0.28) discard;
    gl_FragColor = vec4(vC, 0.8); }`,
  transparent: true, depthWrite: false }));
piedi.frustumCulled = false;
function aggiornaLineePiano() {
  const pos = [], col = [], pp = [], pc = [];
  for (const o of mostrati) {
    if (o.speciale || Math.abs(o.pos.y) < 1.5) continue;      // meno di 150 anni luce dal piano: niente linea
    const c = new THREE.Color(o.stella ? "#fff6dd" : COLORI[o.gruppo] || "#ccc");
    pos.push(o.pos.x, 0, o.pos.z, o.pos.x, o.pos.y, o.pos.z);
    col.push(c.r * 0.5, c.g * 0.5, c.b * 0.5, c.r, c.g, c.b);
    pp.push(o.pos.x, 0, o.pos.z);
    pc.push(c.r, c.g, c.b);
  }
  lineePiano.geometry.dispose();
  lineePiano.geometry = new THREE.BufferGeometry();
  lineePiano.geometry.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  lineePiano.geometry.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  piedi.geometry.dispose();
  piedi.geometry = new THREE.BufferGeometry();
  piedi.geometry.setAttribute("position", new THREE.Float32BufferAttribute(pp, 3));
  piedi.geometry.setAttribute("colore", new THREE.Float32BufferAttribute(pc, 3));
  lineePiano.visible = piedi.visible = $("#c_linee").checked;
}
function aggiornaPin(ora) {
  if (ora - ultimoPin > 300) { ultimoPin = ora; scegliPin(); aggiornaLineePiano(); }
  for (const o of mostrati) {
    const s = schermo(mondo(o));
    if (!s) { o.el.style.display = "none"; continue; }
    o.el.style.display = "flex";
    o.el.style.left = s[0] + "px";
    o.el.style.top = (s[1] + 8) + "px";          // il centro dell'anello sta esattamente sull'oggetto
    o.el.classList.toggle("scelto", o === selezionato);
  }
  for (const e of etichetteBracci) {
    const s = $("#c_bracci").checked ? schermo(galassia.localToWorld(e.pos.clone())) : null;
    e.el.style.display = s ? "block" : "none";
    if (s) { e.el.style.left = s[0] + "px"; e.el.style.top = s[1] + "px"; }
  }
}
let candidatiPin = [];
const punteggioPin = (o) => (o.imp || 0) + (o.comune ? 6 : 0) + (/^M \d+$/.test(o.nome) ? 8 : 0) + (o.wiki_it ? 2 : 0) + (o.foto ? 1 : 0)
  + (o.stella ? 4 - (o.mag || 0) : 0);

// ------------------------------------------------------------------ clic sui punti (oggetti senza pin)
function trovaPunto(x, y) {
  let migliore = null, dmin = 7;
  for (const lista of [oggetti, stelle]) for (const o of lista) {
    if (!visibile(o)) continue;
    const s = schermo(mondo(o));
    if (!s) continue;
    const d = Math.hypot(s[0] - x, s[1] - y);
    if (d < dmin) { dmin = d; migliore = o; }
  }
  return migliore;
}
let giu = null, ultimoMov = 0;
canvas.addEventListener("pointerdown", (e) => (giu = { x: e.clientX, y: e.clientY }));
canvas.addEventListener("pointerup", (e) => {
  if (!giu || Math.hypot(e.clientX - giu.x, e.clientY - giu.y) > 5) return;
  const o = trovaPunto(e.clientX, e.clientY);
  if (o) seleziona(o);
});
canvas.addEventListener("dblclick", (e) => { const o = trovaPunto(e.clientX, e.clientY); if (o) { seleziona(o); volaA(o); } });
canvas.addEventListener("pointermove", (e) => {
  const ora = performance.now();
  const t = $("#suggerimento");
  if (e.buttons) { t.style.display = "none"; return; }
  if (ora - ultimoMov < 70) return;
  ultimoMov = ora;
  const o = trovaPunto(e.clientX, e.clientY);
  if (o) {
    t.innerHTML = `<b>${o.nome}</b>${o.comune ? " · " + o.comune.split(",")[0] : ""}<br><small>${o.tipo} · ${formatoAL(o.al)}</small>`;
    t.style.left = e.clientX + 14 + "px"; t.style.top = e.clientY + 12 + "px"; t.style.display = "block";
    canvas.style.cursor = "pointer";
  } else { t.style.display = "none"; canvas.style.cursor = ""; }
});

// ------------------------------------------------------------------ formati
function numero(x, dec = 0) {
  const [i, d] = Math.abs(x).toFixed(dec).split(".");
  return (x < 0 ? "-" : "") + i.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + (d && +d ? "," + d.replace(/0+$/, "") : "");
}
function formatoAL(al) {
  if (al >= 1e6) return `${numero(al / 1e6, 1)} milioni di anni luce`;
  return `${numero(Math.round(al))} anni luce`;
}

// ------------------------------------------------------------------ scheda
function linkWiki(o) {
  const b = [];
  if (o.wiki_it) b.push(`<a class="wiki" target="_blank" href="https://it.wikipedia.org/wiki/${encodeURIComponent(o.wiki_it.replace(/ /g, "_"))}">🌐 Wikipedia (italiano)</a>`);
  if (o.wiki_en) b.push(`<a class="wiki" target="_blank" href="https://en.wikipedia.org/wiki/${encodeURIComponent(o.wiki_en.replace(/ /g, "_"))}">🌐 Wikipedia (inglese)</a>`);
  const nota = PORTATILE ? `<div style="color:#9aa8c4;font-size:.8em;margin-top:4px">Wikipedia si apre solo se il computer è collegato a Internet.</div>` : "";
  return b.length ? `<div class="bottoni" style="margin-top:8px">${b.join("")}</div>${nota}`
    : `<div style="color:#9aa8c4;font-size:.85em;margin-top:8px">Nessuna pagina di Wikipedia trovata per questo oggetto.</div>`;
}
function seleziona(o) {
  selezionato = o;
  $("#dx").style.display = "block";
  let html = "";
  if (o.speciale === "sole") {
    html = `<h3>☀️ Sole</h3><div class="comune">La nostra stella: noi siamo qui</div>
      <p style="font-size:.92em">Il Sole sta nel braccio di Orione, un ramo minore tra i bracci del Sagittario e di Perseo,
      a circa ${numero(R0 * UA)} anni luce dal centro, poco sopra il piano del disco. Gira attorno al centro a circa 230 km/s:
      un giro completo dura circa 230 milioni di anni.</p>
      <div class="bottoni"><button id="b_vai">🎯 Vai</button>
      <a class="wiki" target="_blank" href="https://it.wikipedia.org/wiki/Sole">🌐 Wikipedia (italiano)</a></div>`;
  } else if (o.speciale === "centro") {
    html = `<h3>⚫ Centro galattico</h3><div class="comune">Sagittarius A*</div>
      <p style="font-size:.92em">Al centro della Via Lattea, nella costellazione del Sagittario, c'è un buco nero di circa
      4 milioni di masse solari, fotografato nel 2022 dall'Event Horizon Telescope. Attorno c'è il rigonfiamento di stelle
      vecchie e la barra, lunga circa 20.000 anni luce.</p>
      <div class="bottoni"><button id="b_vai">🎯 Vai</button>
      <a class="wiki" target="_blank" href="https://it.wikipedia.org/wiki/Sagittarius_A*">🌐 Wikipedia (italiano)</a></div>`;
  } else {
    const p = o.pos, dc = Math.hypot(p.x, p.y, p.z) * UA;
    const nota = o.stato === 2 ? `<div class="nota">⚠️ Distanza non nota: posizione stimata dal tipo di oggetto (${formatoAL(o.al)} è un valore tipico).</div>` : "";
    html = `${o.foto ? `<img src="${URL_FOTO}${encodeURIComponent(o.id)}.jpg" alt="">` : ""}
      <h3>${o.stella ? "✨ " : ""}${o.nome}</h3><div class="comune">${o.comune || ""}</div>${nota}
      <table>
      <tr><td>Tipo</td><td>${o.tipo}</td></tr>
      <tr><td>Distanza dalla Terra</td><td>${formatoAL(o.al)}${o.stato === 0 && o.fonte ? `<br><small style="color:#9aa8c4">${o.fonte}</small>` : ""}</td></tr>
      <tr><td>Dal centro galattico</td><td>${formatoAL(dc)}</td></tr>
      <tr><td>Sopra / sotto il disco</td><td>${numero(Math.round(p.y * UA))} anni luce</td></tr>
      ${o.cost ? `<tr><td>Costellazione</td><td>${NOMI_COST[o.cost] || o.cost}</td></tr>` : ""}
      <tr><td>Coordinate galattiche</td><td>l ${o.l.toFixed(2)}° · b ${o.b >= 0 ? "+" : ""}${o.b.toFixed(2)}°</td></tr>
      ${o.mag != null ? `<tr><td>Magnitudine</td><td>${numero(Number(o.mag), 2)}</td></tr>` : ""}
      ${o.dim ? `<tr><td>Dimensione</td><td>${numero(Number(o.dim), 1)}′</td></tr>` : ""}
      ${o.altri ? `<tr><td>Altri nomi</td><td>${o.altri}</td></tr>` : ""}
      </table>${linkWiki(o)}
      <div class="bottoni" style="margin-top:6px"><button id="b_vai">🎯 Vai</button>
      ${o.stella ? "" : `<button id="b_lista">${lista.has(o.nome) ? "★ Togli dalla lista" : "⭐ Lista da cercare"}</button>
      ${PORTATILE ? "" : `<button id="b_cerca">🔍 Cerca i FITS</button>`}`}</div>
      <div id="msg" style="color:#9aa8c4;font-size:.85em;margin-top:6px"></div>`;
  }
  $("#scheda").innerHTML = html;
  $("#b_vai").onclick = () => volaA(o);
  if ($("#b_lista")) $("#b_lista").onclick = async () => {
    const r = PORTATILE ? commutaListaLocale(o) : await (await fetch("./api/lista", { method: "POST", body: JSON.stringify(o) })).json();
    if (r.errore) { $("#msg").textContent = r.errore; return; }
    r.dentro ? lista.add(o.nome) : lista.delete(o.nome);
    seleziona(o);
    $("#msg").textContent = !r.dentro ? "Tolto dalla lista."
      : PORTATILE ? "Aggiunto. A casa usa «Scarica la lista» (pannello a sinistra) e importala nel programma."
      : "Aggiunto: lo trovi in Ricerca archivi FITS, tendina «Da cercare».";
    aggiornaPannelloLista();
  };
  if ($("#b_cerca")) $("#b_cerca").onclick = async () => {
    const r = await (await fetch("./api/cerca", { method: "POST", body: JSON.stringify(o) })).json();
    $("#msg").textContent = r.errore || "Apro Ricerca archivi FITS…";
  };
}
$("#chiudi").onclick = () => { $("#dx").style.display = "none"; selezionato = null; };

// ------------------------------------------------------------------ lista "da cercare" sulla chiavetta
// Senza server la lista si salva nel browser di questo computer; «Scarica la lista» la salva in un file
// che a casa si aggiunge alla lista vera con:  ViaLattea3D --importa-lista <file>
function leggiListaLocale() {
  try { const d = JSON.parse(localStorage.getItem(CHIAVE_LISTA) || "[]"); return Array.isArray(d) ? d : []; }
  catch { return []; }
}
function commutaListaLocale(o) {
  const l = leggiListaLocale(), c = l.findIndex((x) => x.nome === o.nome);
  if (c >= 0) l.splice(c, 1);
  else {
    const t = new Date(), z = (n) => String(n).padStart(2, "0");
    l.push({ nome: o.nome, ra: Math.round(o.ra * 1e6) / 1e6, dec: Math.round(o.dec * 1e6) / 1e6, tipo: o.tipo || "",
      aggiunto: `${t.getFullYear()}-${z(t.getMonth() + 1)}-${z(t.getDate())} ${z(t.getHours())}:${z(t.getMinutes())}` });
  }
  try { localStorage.setItem(CHIAVE_LISTA, JSON.stringify(l)); }
  catch { return { errore: "Questo browser non permette di salvare la lista (navigazione privata?)." }; }
  return { dentro: c < 0 };
}
function aggiornaPannelloLista() {
  if (!PORTATILE || !$("#lista_n")) return;
  const n = leggiListaLocale().length;
  $("#lista_n").textContent = n ? `${n} oggett${n === 1 ? "o" : "i"} nella lista` : "La lista è vuota";
  $("#b_scarica").disabled = !n;
}
function creaPannelloLista() {
  if (!PORTATILE) return;
  const d = document.createElement("div");
  d.innerHTML = `<h2>Lista da cercare</h2><div id="lista_n" style="color:#9aa8c4;font-size:.85em"></div>
    <div class="bottoni" style="margin-top:6px"><button id="b_scarica">💾 Scarica la lista</button></div>`;
  $("#sx").appendChild(d);
  $("#b_scarica").onclick = () => {
    const blob = new Blob([JSON.stringify(leggiListaLocale(), null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "lista_da_cercare_via_lattea.json";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
  aggiornaPannelloLista();
}

// ------------------------------------------------------------------ movimenti della camera
let volo = null;
function vaiA(target, posCam, seg = null, durata = 1600) {
  seguito = seg;
  volo = { inizio: performance.now(), durata, da: camera.position.clone(), a: posCam, tda: controlli.target.clone(), ta: target };
}
function volaA(o) {
  const p = mondo(o);
  const dist = o.speciale === "centro" ? 160 : o.speciale === "sole" ? 25 : 8;
  const dir = camera.position.clone().sub(p).normalize();
  if (dir.y < 0.25) { dir.y = 0.35; dir.normalize(); }
  vaiA(p, p.clone().add(dir.multiplyScalar(dist)), o);
}
function vistaIniziale() {
  vaiA(new THREE.Vector3(), new THREE.Vector3(420, 620, 680), CENTRO);
}
function attivaVista(id) { ["#v_sole", "#v_centro", "#v_alto", "#v_lato"].forEach((s) => $(s).classList.toggle("attivo", s === id)); }
$("#v_sole").onclick = () => { attivaVista("#v_sole"); volaA(SOLE); };
$("#v_centro").onclick = () => { attivaVista("#v_centro"); vaiA(new THREE.Vector3(), new THREE.Vector3(420, 620, 680), CENTRO); };
$("#v_alto").onclick = () => { attivaVista("#v_alto"); vaiA(new THREE.Vector3(), new THREE.Vector3(0.01, 1150, 0.01), CENTRO); };
$("#v_lato").onclick = () => { attivaVista("#v_lato"); vaiA(new THREE.Vector3(), new THREE.Vector3(0, 40, 1000), CENTRO); };
$("#c_inizio").onclick = () => { attivaVista("#v_centro"); vistaIniziale(); };
$("#ruota").onclick = () => {
  rotazione = !rotazione;
  $("#ruota").textContent = rotazione ? "⏸ Ferma" : "▶ Fai ruotare";
  $("#ruota").classList.toggle("attivo", rotazione);
};

// pulsanti per il portatile senza mouse (tenere premuto) e tastiera:
//   frecce            = muoversi nella galassia (avanti, indietro, a sinistra, a destra)
//   Shift + frecce    = girare la vista attorno al punto guardato (come i pulsanti ◀ ▶ ▲ ▼)
//   PagSu / PagGiù    = salire / scendere rispetto al piano della galassia
//   + −               = avvicinarsi / allontanarsi
const premuti = new Set();
document.querySelectorAll("#comandi button[data-c]").forEach((b) => {
  const c = b.dataset.c;
  b.addEventListener("pointerdown", (e) => { e.preventDefault(); premuti.add(c); b.classList.add("attivo"); });
  for (const ev of ["pointerup", "pointerleave", "pointercancel"]) b.addEventListener(ev, () => { premuti.delete(c); b.classList.remove("attivo"); });
});
const FRECCE = {                                // tasto: [movimento, rotazione con Shift]
  ArrowUp: ["avanti", "su"], ArrowDown: ["indietro", "giu"],
  ArrowLeft: ["sinistra", "sx"], ArrowRight: ["destra", "dx"],
};
const tastiera = new Set();                     // comandi tenuti premuti sulla tastiera
function scrivendo(e) {
  const t = e.target, tag = t && t.tagName;
  return tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)
    || (tag === "INPUT" && !["checkbox", "radio", "button", "range"].includes(t.type));
}
addEventListener("keydown", (e) => {
  if (scrivendo(e)) return;
  if (e.key === "+" || e.key === "=") tastiera.add("piu");
  if (e.key === "-") tastiera.add("meno");
  if (e.key === "PageUp") { tastiera.add("alza"); e.preventDefault(); }
  if (e.key === "PageDown") { tastiera.add("abbassa"); e.preventDefault(); }
  const f = FRECCE[e.key];
  if (f) {
    e.preventDefault();                         // niente scorrimento della pagina
    tastiera.delete(f[0]); tastiera.delete(f[1]);
    tastiera.add(e.shiftKey ? f[1] : f[0]);
  }
});
addEventListener("keyup", (e) => {
  if (e.key === "+" || e.key === "=") tastiera.delete("piu");
  if (e.key === "-") tastiera.delete("meno");
  if (e.key === "PageUp") tastiera.delete("alza");
  if (e.key === "PageDown") tastiera.delete("abbassa");
  const f = FRECCE[e.key];
  if (f) { tastiera.delete(f[0]); tastiera.delete(f[1]); }
});
addEventListener("blur", () => tastiera.clear());   // finestra lasciata con un tasto premuto
const comando = (c) => premuti.has(c) || tastiera.has(c);
const SPOSTAMENTI = ["avanti", "indietro", "sinistra", "destra", "alza", "abbassa"];
function muoviPulsanti(dt) {
  if (!premuti.size && !tastiera.size) return;
  const t = controlli.target;
  // spostamento: camera e punto guardato si muovono insieme, sul piano della galassia;
  // la velocità dipende dalla distanza (da vicino piano, da lontano veloce)
  if (SPOSTAMENTI.some(comando)) {
    const dist = camera.position.distanceTo(t);
    const passo = Math.max(dist, 2) * 0.9 * dt;
    const avanti = t.clone().sub(camera.position).setY(0);
    if (avanti.lengthSq() < 1e-6 * dist * dist) {           // vista dall'alto: "avanti" è il su dello schermo
      avanti.copy(new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion)).setY(0);
      if (camera.position.y < t.y) avanti.negate();
    }
    avanti.normalize();
    const destra = new THREE.Vector3().crossVectors(avanti, new THREE.Vector3(0, 1, 0)).normalize();
    const d = new THREE.Vector3();
    if (comando("avanti")) d.add(avanti);
    if (comando("indietro")) d.sub(avanti);
    if (comando("destra")) d.add(destra);
    if (comando("sinistra")) d.sub(destra);
    if (comando("alza")) d.y += 1;
    if (comando("abbassa")) d.y -= 1;
    if (d.lengthSq() > 0) {
      d.normalize().multiplyScalar(passo);
      camera.position.add(d);
      t.add(d);
      volo = null;
      // da qui in poi la camera segue questo punto mentre la galassia ruota (non più l'oggetto scelto)
      seguito = { pos: galassia.worldToLocal(t.clone()) };
      ["#v_sole", "#v_centro", "#v_alto", "#v_lato"].forEach((s) => $(s).classList.remove("attivo"));
    }
  }
  const rel = camera.position.clone().sub(t);
  if (comando("piu")) rel.multiplyScalar(Math.pow(0.35, dt));
  if (comando("meno")) rel.multiplyScalar(Math.pow(1 / 0.35, dt));
  const sph = new THREE.Spherical().setFromVector3(rel);
  if (comando("sx")) sph.theta -= dt * 0.9;
  if (comando("dx")) sph.theta += dt * 0.9;
  if (comando("su")) sph.phi = Math.max(0.03, sph.phi - dt * 0.9);
  if (comando("giu")) sph.phi = Math.min(Math.PI - 0.03, sph.phi + dt * 0.9);
  sph.radius = Math.min(Math.max(sph.radius, controlli.minDistance), controlli.maxDistance);
  camera.position.copy(t).add(new THREE.Vector3().setFromSpherical(sph));
  camera.lookAt(t);
}
// ------------------------------------------------------------------ ricerca
const norm = (s) => (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[\s\-_.]+/g, "");
$("#cerca").addEventListener("input", () => {
  const q = norm($("#cerca").value), out = $("#risultati");
  out.innerHTML = "";
  if (q.length < 2) return;
  const trovati = [];
  for (const o of [SOLE, CENTRO, ...oggetti, ...stelle]) {
    const k = o.chiave || (o.chiave = norm(o.nome) + "|" + norm(o.comune) + "|" + norm(o.altri));
    if (k.includes(q)) trovati.push([norm(o.nome) === q ? 2 : k.startsWith(q) ? 1 : 0, o.imp || 0, o]);
  }
  trovati.sort((a, b) => b[0] - a[0] || b[1] - a[1]);
  for (const [, , o] of trovati.slice(0, 12)) {
    const d = document.createElement("div");
    d.innerHTML = `<span class="pallino" style="background:${COLORI[o.gruppo] || "#fff"}"></span> ${o.nome}
      <small>${o.comune ? o.comune.split(",")[0] : ""}${o.al ? " · " + formatoAL(o.al) : ""}</small>`;
    d.onclick = () => { seleziona(o); volaA(o); };
    out.appendChild(d);
  }
});

// ------------------------------------------------------------------ filtri
function applicaFiltri() {
  const a = puntiOggetti.geometry.getAttribute("vis");
  oggetti.forEach((o, i) => a.setX(i, visibile(o) ? 1 : 0));
  a.needsUpdate = true;
  puntiStelle.visible = $("#c_stelle").checked;
  ultimoPin = 0;
}

// ------------------------------------------------------------------ ciclo
let ultimo = performance.now();
const liscio = (t) => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const VEL_ROT = (2 * Math.PI) / 2400;       // un giro ogni 40 minuti: appena percettibile (in realtà 230 milioni di anni)
let matGalassia;
function anima(ora) {
  const dt = Math.min(0.1, (ora - ultimo) / 1000);
  ultimo = ora;
  // la galassia ruota (in senso orario vista dal nord galattico); la camera segue l'oggetto scelto
  const primaSeg = seguito && !volo ? mondo(seguito) : null;
  if (rotazione) galassia.rotation.y += VEL_ROT * dt;
  galassia.updateMatrixWorld();
  if (primaSeg) {
    const dopo = mondo(seguito), delta = dopo.sub(primaSeg);
    camera.position.add(delta);
    controlli.target.add(delta);
  }
  if (volo) {
    const t = Math.min(1, (ora - volo.inizio) / volo.durata), e = liscio(t);
    const ta = seguito ? mondo(seguito) : volo.ta;
    const a = volo.a.clone().add(ta.clone().sub(volo.ta));
    camera.position.lerpVectors(volo.da, a, e);
    controlli.target.lerpVectors(volo.tda, ta, e);
    if (t >= 1) volo = null;
  }
  muoviPulsanti(dt);
  controlli.update();
  matGalassia.uniforms.uAltezza.value = innerHeight;
  renderer.render(scena, camera);
  aggiornaPin(ora);
  requestAnimationFrame(anima);
}

// ------------------------------------------------------------------ avvio
async function avvia() {
  D = window.DATI || await (await fetch("./dati/dati.json")).json();
  R0 = D.R0 / UA; Z0 = D.Z0 / UA;
  const F = Object.fromEntries(D.campi.map((c, i) => [c, i]));
  oggetti = D.oggetti.map((r) => ({ id: r[F.id], nome: r[F.nome], comune: r[F.nomi_comuni], altri: r[F.altri_nomi],
    gruppo: r[F.gruppo], tipo: r[F.tipo], cost: r[F.costellazione], ra: r[F.ra], dec: r[F.dec], l: r[F.l], b: r[F.b],
    al: r[F.anni_luce], stato: r[F.stato], fonte: r[F.fonte], mag: r[F.mag], dim: r[F.dim], imp: r[F.importanza],
    foto: r[F.foto], wiki_it: r[F.wiki_it], wiki_en: r[F.wiki_en], pos: posGalattica(r[F.l], r[F.b], r[F.anni_luce]) }));
  const S = Object.fromEntries(D.campi_stelle.map((c, i) => [c, i]));
  stelle = D.stelle.map((r) => ({ stella: true, nome: r[S.nome], ra: r[S.ra], dec: r[S.dec], l: r[S.l], b: r[S.b],
    al: r[S.anni_luce], mag: r[S.mag], hr: r[S.hr], wiki_it: r[S.wiki_it], wiki_en: r[S.wiki_en], gruppo: "Stelle",
    tipo: "stella", stato: 0, imp: 5 - r[S.mag], comune: "", pos: posGalattica(r[S.l], r[S.b], r[S.anni_luce]) }));
  SOLE.pos = new THREE.Vector3(R0, Z0, 0);
  CENTRO.pos = new THREE.Vector3(0, 0, 0);
  matGalassia = creaGalassia();
  creaOggetti();
  galassia.add(lineePiano);
  galassia.add(piedi);
  for (const br of BRACCI) {
    const el = document.createElement("div");
    el.className = "braccio";
    el.textContent = br.nome;
    contPin.appendChild(el);
    etichetteBracci.push({ el, pos: puntoBraccio(br.j, raggioEtichetta(br.j)) });
  }
  { const el = document.createElement("div"); el.className = "braccio"; el.textContent = "Braccio di Orione";
    contPin.appendChild(el); etichetteBracci.push({ el, pos: new THREE.Vector3(R0 + 22, 0, 16) }); }
  // i pin: prima gli oggetti con un nome comune, i Messier, i più importanti
  candidatiPin = [...oggetti, ...stelle.filter((s) => s.mag < 3 || s.al < 20)].sort((a, b) => punteggioPin(b) - punteggioPin(a));
  // caselle dei tipi
  const conteggi = {};
  oggetti.forEach((o) => (conteggi[o.gruppo] = (conteggi[o.gruppo] || 0) + 1));
  for (const g of Object.keys(COLORI)) {
    if (!conteggi[g]) continue;
    const l = document.createElement("label");
    l.className = "casella";
    l.innerHTML = `<input type="checkbox" checked><span class="pallino" style="background:${COLORI[g]}"></span>${g}<span class="num">${numero(conteggi[g])}</span>`;
    l.querySelector("input").onchange = (e) => { e.target.checked ? gruppiAttivi.add(g) : gruppiAttivi.delete(g); applicaFiltri(); };
    $("#gruppi").appendChild(l);
  }
  ["#c_stelle", "#c_pin", "#c_bracci", "#c_misurate", "#c_linee"].forEach((s) => ($(s).onchange = applicaFiltri));
  $("#n_pin").oninput = () => (ultimoPin = 0);
  scegliPin();
  $("#luce").oninput = (e) => (luce.value = parseFloat(e.target.value));
  if (PORTATILE) { lista = new Set(leggiListaLocale().map((x) => x.nome)); creaPannelloLista(); }
  else try { lista = new Set(await (await fetch("./api/lista")).json()); } catch { /* lista non disponibile */ }
  dimensiona();
  addEventListener("resize", dimensiona);
  camera.position.set(420, 620, 680);
  controlli.target.set(0, 0, 0);
  seguito = CENTRO;
  $("#caricamento").style.display = "none";
  console.log(`Via Lattea 3D: ${oggetti.length} oggetti, ${stelle.length} stelle`);
  window.__vl = { oggetti, stelle, camera, seleziona, volaA, mondo, SOLE };
  requestAnimationFrame(anima);
}
avvia().catch((e) => { $("#stato_car").textContent = "Errore: " + e.message; console.error(e); });
