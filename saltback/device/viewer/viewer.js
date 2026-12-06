/* Saltback drain node viewer: a small CAD workspace around the same GLB people download and the part list from parts.json,
   for two revisions: Rev B (device/cad/node_b.py -> b/) and Rev A (device/cad/saltback_node.py -> ./). Nothing is drawn by hand.
   Rev B parts are made of bodies named "<part>~<finish>" (pcb_blue, gold, steel, ...); each finish gets its own material. */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const REVS = {
  b: { files: () => Promise.all([import('./b/node-glb.js'), import('./b/parts.js')]), housing: ['B-101', 'B-102'],
       cables: ['B-409', 'B-410', 'B-504'], noEdges: ['B-209', 'B-409', 'B-410', 'B-504'], cut: 'B-101', tree: 'out-b' },
  a: { files: () => Promise.all([import('./node-glb.js'), import('./parts.js')]), housing: ['SB-101', 'SB-102', 'SB-103'],
       cables: ['SB-407', 'SB-504'], noEdges: ['SB-407', 'SB-504'], cut: 'SB-101', tree: 'out' },
};
const revOfHash = () => (/^#sb-/i.test(location.hash) ? 'a' : 'b');
let REV = revOfHash(), NODE = null, PARTS = [], byPn = {};

const IN_CLAUDE = /claude\.ai|claudeusercontent|anthropic/.test(location.hostname) || !!location.ancestorOrigins?.length;
const PAGE_URL = IN_CLAUDE ? 'https://claude.ai/artifact/83HRbmsx6TSDZJ3TNaD3Jd' : '';
const APP_URL = IN_CLAUDE ? 'https://claude.ai/artifact/AH6wXhn5TmQdTVGgkWpHCx' : '../../web/';
const BUILD_URL = IN_CLAUDE ? 'https://saltback.netlify.app/build/' : '../../build/';
const DRAW_URL = IN_CLAUDE ? 'https://saltback.netlify.app/device/drawings/' : '../drawings/';
const GH_TREE = () => `https://github.com/pingusbot67-wq/diamond-challenge-stuff/tree/claude/clever-fermi-0by41q/saltback/device/${REVS[REV].tree}`;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const pnOfNode = name => (byPn[name] ? name : byPn[name.replace(/-\d+$/, '')] ? name.replace(/-\d+$/, '') : null);
let toastT;
const toast = t => { const el = $('toast'); el.textContent = t; el.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { el.hidden = true; }, 2200); };
const hidden = new Set();

/* ---------------- panel ---------------- */
const money = v => `$${Math.round(v)}`;
const EYE = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8 12.1 12.5 8 12.5 1.5 8 1.5 8Z"/><circle cx="8" cy="8" r="2"/></svg>';
const EYE_OFF = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M2 2l12 12M6.6 3.7A6.6 6.6 0 0 1 8 3.5c4.1 0 6.5 4.5 6.5 4.5a11 11 0 0 1-1.9 2.4M4.2 4.9A11 11 0 0 0 1.5 8S3.9 12.5 8 12.5a6.4 6.4 0 0 0 3-.8"/></svg>';
function renderHead() {
  const printed = PARTS.filter(p => p.printed), gPrinted = printed.reduce((a, p) => a + (p.mass_g || 0), 0);
  const bodies = PARTS.reduce((a, p) => a + (p.solids || 1) * p.nodes.length, 0);
  $('facts').innerHTML = [['Part numbers', PARTS.length], [`Printed · ${Math.round(gPrinted)} g`, printed.length], [REV === 'b' ? 'Per node' : 'Parts cost', `≈ ${money(NODE.total_usd)}`]]
    .map(([k, v]) => `<div><div class="k">${k}</div><div class="v">${v}</div></div>`).join('');
  $('files').innerHTML = `<a class="chip solid" href="${esc(NODE.assembly.step)}" target="_blank" rel="noopener">Assembly <span class="ext">STEP</span></a>
    <a class="chip" href="${esc(NODE.assembly.glb)}" target="_blank" rel="noopener">Assembly <span class="ext">GLB</span></a>
    <a class="chip" href="${GH_TREE()}" target="_blank" rel="noopener">Every part <span class="ext">STEP · STL</span></a>
    ${NODE.drawings ? `<a class="chip" href="${DRAW_URL}" target="_blank" rel="noopener">Drawings <span class="ext">PDF</span></a>` : ''}
    <a class="chip" href="${BUILD_URL}" target="_blank" rel="noopener">Build guide <span class="ext">↗</span></a>
    <a class="chip" href="${APP_URL}" target="_blank" rel="noopener">Saltback app <span class="ext">↗</span></a>`;
  document.querySelectorAll('[data-rev]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.rev === REV)));
  $('brandRev').textContent = `DRAIN NODE · REV ${NODE.rev}`;
  $('tbRev').textContent = NODE.rev;
  $('tbTitle').textContent = `Saltback drain node · ${bodies} bodies`;
  $('revNote').textContent = REV === 'b' ? 'Built from the AliExpress parts list: ESP32-C3, RS485 conductivity sensor, junction box.'
    : 'The first design: DFRobot probes, printed box, cellular modem.';
  $('footNote').hidden = REV !== 'b';
}
const tagOf = p => (p.optional ? 'optional' : p.printed ? 'print' : p.kind === 'Purchased' ? 'buy' : 'make');
function renderGroups() {
  $('groups').innerHTML = Object.entries(NODE.subassemblies).map(([sub, name]) => {
    const ps = PARTS.filter(p => p.sub === sub), cost = Math.round(ps.filter(p => !p.optional).reduce((a, p) => a + (p.usd || 0), 0));
    return `<section class="group"><h3><span>${esc(name)}</span><span class="mono">${sub} · $${cost}</span></h3>${ps.map(p => { const off = hidden.has(p.pn);
      return `<div class="rw${off ? ' off' : ''}"><button class="row" type="button" data-pn="${p.pn}" aria-current="${p.pn === sel}"><span class="sw" style="background:${p.color}"></span><span class="pn">${p.pn}</span>
        <span class="nm">${esc(p.name)}${p.qty > 1 ? ` <span class="mono" style="color:var(--muted)">×${p.qty}</span>` : ''}</span><span class="tag ${p.printed ? 'p' : ''}">${tagOf(p)}</span></button>
        <button class="eye" type="button" data-eye="${p.pn}" aria-pressed="${!off}" aria-label="${off ? 'Show' : 'Hide'} ${p.pn}">${off ? EYE_OFF : EYE}</button></div>`; }).join('')}</section>`;
  }).join('');
  $('treeCount').textContent = `${PARTS.length} parts${hidden.size ? ` · ${hidden.size} hidden` : ''}`;
  $('showAll').hidden = !hidden.size;
}
function renderCard() {
  const p = byPn[sel];
  $('tbPart').textContent = p ? `${p.pn} · ${p.name}` : isolate ? 'Pick a part' : 'Full assembly';
  if (!p) { $('card').innerHTML = ''; return; }
  const size = p.size_mm.map(v => v.toFixed(v < 10 ? 1 : 0)).join(' × ');
  const fins = (p.finishes || []).map(f => `<span><i style="background:${NODE.finishes?.[f] || p.color}"></i>${f.replace(/_/g, ' ')}</span>`).join('');
  $('card').innerHTML = `<article class="card"><div class="top"><button class="close" type="button" id="cClose" aria-label="Close">×</button>
      <div class="pn">${p.pn} · ${esc(p.subName)}</div><h2>${esc(p.name)}</h2>${p.note ? `<p class="note">${esc(p.note)}</p>` : ''}</div>
    <dl><dt>Made by</dt><dd>${esc(p.kind)}</dd><dt>Material</dt><dd>${esc(p.material)}</dd><dt>Size</dt><dd class="mono">${size} mm</dd>
      <dt>Volume</dt><dd class="mono">${p.volume_cm3} cm³${p.mass_g ? ` · ${p.mass_g} g` : ''}</dd>
      ${p.solids ? `<dt>Bodies</dt><dd class="mono">${p.solids}${p.qty > 1 ? ' each' : ''}</dd>` : ''}${fins ? `<dt>Finishes</dt><dd class="fins">${fins}</dd>` : ''}
      <dt>Quantity</dt><dd class="mono">${p.qty}</dd>
      <dt>Cost</dt><dd class="mono">${p.usd_high ? `$${p.usd_low}–${p.usd_high}${p.qty > 1 ? ' for all' : ''}` : p.usd ? `≈ $${p.usd}${p.qty > 1 ? ' for all' : ''}` : 'included'}</dd>
      ${p.search ? `<dt>Search</dt><dd>${esc(p.search)}</dd>` : ''}${p.added ? '<dt>Note</dt><dd>Not on the original parts list: added so the node can be built and mounted.</dd>' : ''}${p.optional ? '<dt>Status</dt><dd>Optional</dd>' : ''}</dl>
    <div class="acts">${p.buy ? `<a class="chip solid" href="${esc(p.buy)}" target="_blank" rel="noopener">Buy</a>` : ''}
      <a class="chip" href="${esc(p.files.step)}" target="_blank" rel="noopener">${p.pn} <span class="ext">STEP</span></a>
      <a class="chip" href="${esc(p.files.stl)}" target="_blank" rel="noopener">${p.pn} <span class="ext">STL</span></a>
      ${p.printed && NODE.drawings ? `<a class="chip" href="${DRAW_URL}#${p.pn.toLowerCase()}" target="_blank" rel="noopener">Drawing <span class="ext">↗</span></a>` : ''}
      <button class="chip" type="button" id="cCopy">Copy link</button></div></article>`;
  $('cClose').onclick = () => select(null);
  $('cCopy').onclick = async () => { const url = `${PAGE_URL || location.href.split('#')[0]}#${p.pn.toLowerCase()}`;
    try { await navigator.clipboard.writeText(url); toast('Link copied'); } catch { toast(url); } };
}
$('groups').addEventListener('click', e => {
  const eye = e.target.closest('[data-eye]');
  if (eye) { const pn = eye.dataset.eye; hidden.has(pn) ? hidden.delete(pn) : hidden.add(pn); if (hidden.has(sel)) sel = null; renderGroups(); renderCard(); paint(); return; }
  const b = e.target.closest('[data-pn]'); if (b) select(b.dataset.pn === sel ? null : b.dataset.pn, true);
});
$('showAll').addEventListener('click', () => { hidden.clear(); renderGroups(); paint(); });

/* ---------------- 3D ---------------- */
// glTF is Y-up in metres; the CAD is Z-up in millimetres. CAD axes in scene space: x -> +x, y -> -z, z -> +y.
const AX = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 0, -1), z: new THREE.Vector3(0, 1, 0) };
const stage = $('stage');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(2, devicePixelRatio || 1));
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.localClippingEnabled = true;
renderer.autoClear = false;
stage.prepend(renderer.domElement);
const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(renderer), 0.04).texture;
const ORTHO_H = 1;   // metres of scene visible at zoom 1
const persp = new THREE.PerspectiveCamera(30, 1, 0.005, 20), ortho = new THREE.OrthographicCamera(-0.5, 0.5, 0.5, -0.5, -20, 20);
[persp, ortho].forEach(c => c.layers.enable(1));   // layer 1: edges and section caps (drawn, never picked)
let camera = persp;
const controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true; controls.dampingFactor = 0.08; controls.screenSpacePanning = true;
const sun = new THREE.DirectionalLight(0xffffff, 1.4); sun.position.set(0.7, 1.4, 0.9); sun.castShadow = true;
Object.assign(sun.shadow.camera, { left: -0.5, right: 0.5, top: 0.6, bottom: -0.6, near: 0.1, far: 4 }); sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004;
scene.add(sun, new THREE.HemisphereLight(0xffffff, 0x8a8f94, 0.35));
const ground = new THREE.Mesh(new THREE.PlaneGeometry(6, 6), new THREE.ShadowMaterial({ opacity: 0.12 }));
ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
const gridMinor = new THREE.GridHelper(1.2, 120), gridMajor = new THREE.GridHelper(1.2, 12);
[gridMinor, gridMajor].forEach(g => { g.material.transparent = true; g.material.depthWrite = false; ground.parent.add(g); });
const section = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
const lineMat = new THREE.LineBasicMaterial({ transparent: true, opacity: 0.22, depthWrite: false });
const selLineMat = new THREE.LineBasicMaterial({ transparent: true, opacity: 0.85, depthWrite: false });
const css = k => getComputedStyle(document.documentElement).getPropertyValue(k).trim();
const accent = new THREE.Color(), paper = new THREE.Color(), BLACK = new THREE.Color(0);
function readTheme() {
  lineMat.color.set(css('--ink')); accent.set(css('--accent')); selLineMat.color.copy(accent); paper.set(css('--paper'));
  const dark = paper.getHSL({}).l < 0.5;
  gridMinor.material.color.set(css('--ink')); gridMinor.material.opacity = dark ? 0.05 : 0.06;
  gridMajor.material.color.set(css('--ink')); gridMajor.material.opacity = dark ? 0.12 : 0.13;
  if (root) paint();
}

/* materials: one set per finish (Rev B) or per part (Rev A) */
const FINISH = {
  metal: { metalness: 0.9, roughness: 0.28 }, steel: { metalness: 0.85, roughness: 0.34 }, gold: { metalness: 1, roughness: 0.3 }, brass: { metalness: 0.95, roughness: 0.36 },
  foil: { metalness: 0.9, roughness: 0.22 }, pcb_blue: { roughness: 0.4, clearcoat: 0.6, clearcoatRoughness: 0.35 }, pcb_black: { roughness: 0.4, clearcoat: 0.6, clearcoatRoughness: 0.35 },
  pcb_green: { roughness: 0.4, clearcoat: 0.6, clearcoatRoughness: 0.35 }, fr4: { roughness: 0.62 }, ic: { roughness: 0.55 }, ceramic: { roughness: 0.45 }, rubber: { roughness: 0.92 },
  silica: { roughness: 0.95 }, cell_blue: { roughness: 0.3, clearcoat: 0.8, clearcoatRoughness: 0.2 }, pvc: { roughness: 0.45 }, abs_grey: { roughness: 0.5 }, abs_white: { roughness: 0.5 },
  asa_graphite: { roughness: 0.78 }, asa_orange: { roughness: 0.72 }, graphite: { roughness: 0.7, metalness: 0.2 },
};
const legacyFinish = m => /stainless|steel/i.test(m) ? { metalness: 0.85, roughness: 0.32 } : /PCB/.test(m) ? { metalness: 0.15, roughness: 0.5 }
  : /Li-ion/.test(m) ? { metalness: 0.2, roughness: 0.38 } : /PVC/.test(m) ? { metalness: 0, roughness: 0.48 } : { metalness: 0, roughness: 0.62 };
function finishOf(mesh, meta) {
  for (let o = mesh; o; o = o.parent) { const i = o.name?.indexOf('~'); if (i > 0) { const f = o.name.slice(i + 1); return { color: NODE.finishes?.[f] || meta.color, props: FINISH[f] || { roughness: 0.55 }, f }; } }
  return { color: meta.color, props: legacyFinish(meta.material), f: null };
}
const objs = {};   // pn -> [{ obj, home, meshes }]
let root, whole = new THREE.Box3(), explode = 0, explodeTo = 0, sel = null, hover = null, xray = false, sectionOn = false, isolate = false, disp = 'edges';

let loading = null;
async function load(rev) {
  REV = rev; const myLoad = loading = Symbol();
  const msg = $('loading') || stage.appendChild(Object.assign(document.createElement('div'), { id: 'loading', className: 'loading' }));
  msg.textContent = 'Loading model…';
  if (root) { scene.remove(root); root.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); }); root = null; }
  for (const k of Object.keys(objs)) delete objs[k];
  hidden.clear(); clearMeasure();
  let mods;
  try { mods = await REVS[rev].files(); } catch (err) { msg.textContent = `The model could not load: ${err.message || err}`; return; }
  if (myLoad !== loading) return;
  const [{ GLB }, { NODE: node }] = mods; NODE = node; PARTS = NODE.parts; byPn = Object.fromEntries(PARTS.map(p => [p.pn, p]));
  sel = byPn[location.hash.slice(1).toUpperCase()] ? sel : null; explode = explodeTo = 0; $('explodeR').value = 0;
  renderHead(); renderGroups(); renderCard();
  const bin = atob(GLB), buf = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  loader.parse(buf.buffer, '', gltf => {
    if (myLoad !== loading) return;
    root = gltf.scene; scene.add(root);
    const noEdges = REVS[REV].noEdges;
    root.traverse(o => {
      const pn = o.name && pnOfNode(o.name); if (!pn || o.parent?.name && pnOfNode(o.parent.name)) return;
      const meta = byPn[pn], meshes = [];
      const found = []; o.traverse(m => { if (m.isMesh) found.push(m); });   // collect first: caps and edges get added as children below
      found.forEach(m => {
        const { color, props } = finishOf(m, meta), base = new THREE.Color(color);
        m.userData.shade = new THREE.MeshPhysicalMaterial({ color: base, metalness: 0, ...props, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
        m.userData.flat = new THREE.MeshBasicMaterial({ color: paper, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
        const capColor = base.clone().lerp(new THREE.Color(0x14171a), 0.35);
        const cap = new THREE.Mesh(m.geometry, new THREE.MeshBasicMaterial({ color: capColor, side: THREE.BackSide, clippingPlanes: [section] }));
        cap.layers.set(1); cap.visible = false; m.add(cap); m.userData.cap = cap;
        m.material = m.userData.shade; m.castShadow = m.receiveShadow = true; m.userData.pn = pn; meshes.push(m);
        const tris = m.geometry.index ? m.geometry.index.count / 3 : m.geometry.attributes.position.count / 3;
        if (!noEdges.includes(pn) && tris < 60000) { const l = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 28), lineMat); l.layers.set(1); m.add(l); m.userData.edges = l; } });
      (objs[pn] = objs[pn] || []).push({ obj: o, home: o.position.clone(), meshes });
    });
    root.updateMatrixWorld(true); whole = new THREE.Box3().setFromObject(root);
    ground.position.y = whole.min.y - 0.001;
    const c = whole.getCenter(new THREE.Vector3());
    [gridMinor, gridMajor].forEach(g => g.position.set(c.x, whole.min.y - 0.0008, c.z));
    $('loading')?.remove(); resize(); setView('iso', false); fromHash(); paint();
  }, err => { $('loading').textContent = `The model could not load: ${err.message || err}`; });
}

/* ---------------- camera: views, fit, ortho ---------------- */
const VIEWS = { iso: new THREE.Vector3(0.62, 0.45, 1), front: new THREE.Vector3(0, 0, 1), top: new THREE.Vector3(0, 1, 0.002), right: new THREE.Vector3(1, 0, 0) };
Object.values(VIEWS).forEach(v => v.normalize());
let view = 'iso', fly = null;
function visibleBox() {
  const b = new THREE.Box3();
  for (const list of Object.values(objs)) for (const { obj } of list) if (obj.visible) b.expandByObject(obj);
  return b.isEmpty() ? whole.clone() : b;
}
function frame(box, animate = true, pad = 1.08, dir) {
  dir = (dir || camera.position.clone().sub(controls.target)).clone().normalize();
  const sph = box.getBoundingSphere(new THREE.Sphere()), r = Math.max(sph.radius, 0.02) * pad, c = sph.center;
  const half = THREE.MathUtils.degToRad(persp.fov / 2), halfW = Math.atan(Math.tan(half) * persp.aspect);
  const dist = r / Math.sin(Math.min(half, halfW));
  const zoom = ORTHO_H / (2 * r * Math.max(1, 1 / persp.aspect));
  fly = { t: animate && !reduceMotion ? 0 : 1, fromT: controls.target.clone(), fromP: camera.position.clone(), fromZ: ortho.zoom,
          toT: c.clone(), toP: c.clone().addScaledVector(dir, dist), toZ: zoom };
  if (fly.t === 1) step(1);
}
function step(k) {
  controls.target.lerpVectors(fly.fromT, fly.toT, k); camera.position.lerpVectors(fly.fromP, fly.toP, k);
  if (camera === ortho) { ortho.zoom = fly.fromZ + (fly.toZ - fly.fromZ) * k; ortho.updateProjectionMatrix(); } else ortho.zoom = fly.toZ;
}
function setView(name, animate = true) {
  view = name; document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === name)));
  if (root) frame(sel && isolate ? partBox(sel) : visibleBox(), animate, 1.08, VIEWS[name]); updateTb();
}
function setOrtho(on) {
  const next = on ? ortho : persp; if (next === camera) return;
  const dir = camera.position.clone().sub(controls.target), dist = dir.length(), half = THREE.MathUtils.degToRad(persp.fov / 2);
  if (on) { ortho.zoom = ORTHO_H / (2 * dist * Math.tan(half)); ortho.position.copy(camera.position); }
  else persp.position.copy(controls.target).addScaledVector(dir.normalize(), ORTHO_H / ortho.zoom / 2 / Math.tan(half));
  next.up.copy(camera.up); next.quaternion.copy(camera.quaternion);
  camera = next; controls.object = camera; fly = null; resize(); controls.update(); updateTb();
  $('bOrtho').setAttribute('aria-pressed', String(on));
}
function updateTb() { $('tbView').textContent = `${view === 'free' ? 'Free' : view[0].toUpperCase() + view.slice(1)} · ${camera === ortho ? 'ortho' : 'persp'}`; }
controls.addEventListener('start', () => { if (view !== 'free') { view = 'free'; document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', 'false')); updateTb(); } });

/* ---------------- display ---------------- */
function paint() {
  const cables = REVS[REV].cables;
  for (const [pn, list] of Object.entries(objs)) for (const { obj, meshes } of list) {
    const housing = REVS[REV].housing.includes(pn), on = pn === sel, hov = pn === hover;
    obj.visible = !hidden.has(pn) && (!isolate || !sel || on) && !(cables.includes(pn) && explode > 0.25);
    for (const m of meshes) {
      const see = xray && housing && !on, mat = disp === 'lines' ? m.userData.flat : m.userData.shade;
      m.material = mat;
      Object.assign(mat, { transparent: see, opacity: see ? (disp === 'lines' ? 0 : 0.14) : 1, depthWrite: !see });
      mat.clippingPlanes = sectionOn ? [section] : [];
      if (disp === 'lines') mat.color.copy(on ? accent.clone().lerp(paper, 0.72) : hov ? accent.clone().lerp(paper, 0.86) : paper);
      else { const tint = !(isolate && on) && (on || hov); mat.emissive.copy(tint ? accent : BLACK); mat.emissiveIntensity = tint ? (on ? 0.1 : 0.07) : 0; }
      m.castShadow = disp !== 'lines';
      m.userData.cap.visible = sectionOn && !see;
      if (m.userData.edges) { const e = m.userData.edges; e.material = on && !isolate ? selLineMat : lineMat; e.visible = (disp !== 'shaded' || (on && !isolate)) && !(see && disp !== 'lines'); }
    }
  }
  lineMat.opacity = disp === 'lines' ? 0.9 : 0.22;
  lineMat.clippingPlanes = selLineMat.clippingPlanes = sectionOn ? [section] : [];
  ground.visible = disp !== 'lines';
}
function partBox(pn) { const b = new THREE.Box3(); (objs[pn] || []).forEach(({ obj }) => b.expandByObject(obj)); return b; }
function select(pn, fromList = false) {
  sel = pn && byPn[pn] ? pn : null;
  if (sel) hidden.delete(sel);
  renderGroups(); renderCard(); paint();
  try { history.replaceState(null, '', sel ? `#${sel.toLowerCase()}` : location.pathname + location.search); } catch {}
  if (sel && root) { const b = partBox(sel), s = b.getSize(new THREE.Vector3()).length();
    frame(isolate ? b : b.clone().expandByScalar(Math.max(0.05, s * 0.7)), true, isolate ? 1.15 : 1.0); }
  if (sel && fromList && matchMedia('(max-width: 900px)').matches) stage.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth' });
}
function fromHash() { if (revOfHash() !== REV && location.hash.length > 1) { load(revOfHash()); return; }
  const id = location.hash.slice(1).toUpperCase(); if (byPn[id]) select(id); else { renderGroups(); renderCard(); paint(); } }
window.addEventListener('hashchange', fromHash);

/* ---------------- section ---------------- */
let secAxis = 'x', secSign = 1, secVal = 0;   // keep the side where (CAD axis · p) * sign <= value * sign
function axisRange(a) {
  const ax = AX[a], c = [whole.min, whole.max], vals = [];
  for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) vals.push(ax.dot(new THREE.Vector3(c[x].x, c[y].y, c[z].z)));
  return [Math.min(...vals), Math.max(...vals)];
}
function applySection() {
  section.normal.copy(AX[secAxis]).multiplyScalar(-secSign); section.constant = secVal * secSign;
  const [lo, hi] = axisRange(secAxis), r = $('secR');
  r.min = lo; r.max = hi; r.step = (hi - lo) / 1000; r.value = secVal;
  $('secV').textContent = `${secAxis} = ${(secVal * 1000).toFixed(1)} mm`;
  document.querySelectorAll('[data-axis]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.axis === secAxis)));
}
function setSectionAxis(a, reframe = true) {
  secAxis = a; secSign = a === 'y' ? -1 : 1;   // y: keep the street side so the cut faces the front view
  const box = partBox(REVS[REV].cut); secVal = AX[a].dot(box.isEmpty() ? whole.getCenter(new THREE.Vector3()) : box.getCenter(new THREE.Vector3()));
  applySection();
  if (reframe && root) { const d = AX[a].clone().multiplyScalar(secSign).add(new THREE.Vector3(0.28, 0.32, 0.28)).normalize();
    view = 'free'; updateTb(); frame(partBox(REVS[REV].cut).expandByScalar(0.03), true, 1.05, d); }
}
document.querySelectorAll('[data-axis]').forEach(b => b.addEventListener('click', () => setSectionAxis(b.dataset.axis)));
$('secR').addEventListener('input', e => { secVal = +e.target.value; applySection(); });
$('secFlip').addEventListener('click', () => { secSign = -secSign; applySection(); });

/* ---------------- measure ---------------- */
let measuring = false, mpts = [];
const mGroup = new THREE.Group(); scene.add(mGroup);
const mMat = new THREE.LineBasicMaterial({ color: 0xe8590c, depthTest: false, transparent: true }), pMat = new THREE.PointsMaterial({ size: 9, sizeAttenuation: false, depthTest: false, color: 0xe8590c, transparent: true });
function clearMeasure() { mpts = []; mGroup.clear(); $('mlabel').hidden = true; }
function addPoint(p) {
  if (mpts.length === 2) clearMeasure();
  mpts.push(p.clone()); mGroup.clear(); mMat.color.copy(accent); pMat.color.copy(accent);
  const pts = new THREE.Points(new THREE.BufferGeometry().setFromPoints(mpts), pMat); pts.renderOrder = 10; mGroup.add(pts);
  if (mpts.length === 2) {
    const ln = new THREE.Line(new THREE.BufferGeometry().setFromPoints(mpts), mMat); ln.renderOrder = 10; mGroup.add(ln);
    const d = mpts[1].clone().sub(mpts[0]), mm = v => (v * 1000).toFixed(1);
    $('mlabel').innerHTML = `${mm(d.length())} mm<small>Δx ${mm(Math.abs(d.x))} · Δy ${mm(Math.abs(d.z))} · Δz ${mm(Math.abs(d.y))}</small>`;
    $('mlabel').hidden = false;
  } else toast('Click a second point');
}

/* ---------------- dock and toolbar ---------------- */
document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
$('bFit').addEventListener('click', () => { if (root) frame(sel ? partBox(sel).expandByScalar(0.02) : visibleBox()); });
$('bOrtho').addEventListener('click', () => setOrtho(camera !== ortho));
const setGrid = on => { gridMinor.visible = gridMajor.visible = on; $('bGrid').setAttribute('aria-pressed', String(on)); };
$('bGrid').addEventListener('click', () => setGrid(!gridMinor.visible));
document.querySelectorAll('[data-disp]').forEach(b => b.addEventListener('click', () => { disp = b.dataset.disp;
  document.querySelectorAll('[data-disp]').forEach(x => x.setAttribute('aria-pressed', String(x === b))); paint(); }));
const toggle = (id, fn) => $(id).addEventListener('click', e => { const on = e.currentTarget.getAttribute('aria-pressed') !== 'true'; e.currentTarget.setAttribute('aria-pressed', String(on)); fn(on); paint(); });
toggle('bSection', on => { sectionOn = on; $('secp').hidden = !on; if (on) setSectionAxis(secAxis); });
toggle('bXray', on => { xray = on; });
toggle('bIsolate', on => { isolate = on; if (on && !sel) toast('Pick a part to isolate'); renderCard(); if (sel) select(sel); else if (!on && root) frame(visibleBox()); });
toggle('bMeasure', on => { measuring = on; stage.classList.toggle('measuring', on); if (on) toast('Click two points on the model'); else clearMeasure(); });
$('explodeR').addEventListener('input', e => { explodeTo = +e.target.value; });
document.querySelectorAll('[data-rev]').forEach(b => b.addEventListener('click', () => { if (b.dataset.rev === REV) return; sel = null;
  try { history.replaceState(null, '', location.pathname + location.search); } catch {} load(b.dataset.rev); }));
addEventListener('keydown', e => {
  if (e.target.closest('input, textarea') || e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key.toLowerCase(), click = id => $(id).click();
  if (k === 'escape') { if (mpts.length) clearMeasure(); else select(null); }
  else if ({ 0: 'iso', 1: 'front', 2: 'top', 3: 'right' }[k]) setView({ 0: 'iso', 1: 'front', 2: 'top', 3: 'right' }[k]);
  else if (k === 'f') click('bFit'); else if (k === 'o') click('bOrtho'); else if (k === 'g') click('bGrid');
  else if (k === 'm') click('bMeasure'); else if (k === 's') click('bSection'); else if (k === 'x') click('bXray'); else return;
  e.preventDefault();
});

/* ---------------- hover and click ---------------- */
const ray = new THREE.Raycaster(), ptr = new THREE.Vector2(), tip = $('tip');
function hitAt(e) {
  const r = renderer.domElement.getBoundingClientRect(); ptr.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
  ray.setFromCamera(ptr, camera);
  return root && ray.intersectObject(root, true).find(h => h.object.isMesh && h.object.layers.isEnabled(0) && visibleUp(h.object) && h.object.material.opacity > 0.5
    && (!sectionOn || section.distanceToPoint(h.point) >= -1e-5));
}
const visibleUp = o => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
renderer.domElement.addEventListener('pointermove', e => {
  if (e.buttons) return;
  const h = hitAt(e), pn = h ? h.object.userData.pn : null; if (pn !== hover) { hover = pn; paint(); }
  renderer.domElement.style.cursor = measuring ? '' : pn ? 'pointer' : '';
  if (pn && !measuring) { const r = stage.getBoundingClientRect(); tip.innerHTML = `<span class="mono">${pn}</span>${esc(byPn[pn].name)}`; tip.hidden = false;
    tip.style.left = `${e.clientX - r.left}px`; tip.style.top = `${e.clientY - r.top}px`; } else tip.hidden = true;
});
renderer.domElement.addEventListener('pointerleave', () => { hover = null; tip.hidden = true; paint(); });
let down = null;
renderer.domElement.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', e => { if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
  const h = hitAt(e);
  if (measuring) { if (h) addPoint(h.point); return; }
  const pn = h ? h.object.userData.pn : null; select(pn === sel ? null : pn); });

/* ---------------- axis triad (CAD axes: Z up) ---------------- */
const tri = new THREE.Scene(), triCam = new THREE.OrthographicCamera(-1.7, 1.7, 1.7, -1.7, 0.1, 10);
function label(t, color) {
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d');
  g.fillStyle = color; g.font = '600 40px "IBM Plex Mono", monospace'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(t, 32, 34);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), depthTest: false })); s.scale.setScalar(0.62); return s;
}
for (const [a, col] of [['x', '#e03131'], ['y', '#2f9e44'], ['z', '#1c7ed6']]) {
  const d = AX[a];
  tri.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), d.clone()]), new THREE.LineBasicMaterial({ color: col })));
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.28, 12), new THREE.MeshBasicMaterial({ color: col }));
  cone.position.copy(d); cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d); tri.add(cone);
  const l = label(a.toUpperCase(), col); l.position.copy(d.clone().multiplyScalar(1.42)); tri.add(l);
}

/* ---------------- render loop ---------------- */
function resize() {
  const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h, false);
  persp.aspect = w / h; persp.updateProjectionMatrix();
  Object.assign(ortho, { left: -ORTHO_H / 2 * w / h, right: ORTHO_H / 2 * w / h, top: ORTHO_H / 2, bottom: -ORTHO_H / 2 }); ortho.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(stage);
const clock = new THREE.Clock(), v3 = new THREE.Vector3();
function loop() {
  requestAnimationFrame(loop);
  const raw = clock.getDelta(), dt = Math.min(0.05, raw);
  if (Math.abs(explode - explodeTo) > 1e-4) {
    const was = explode > 0.25;
    explode += (explodeTo - explode) * Math.min(1, dt * (reduceMotion ? 60 : 7));
    if (Math.abs(explode - explodeTo) < 1e-3) explode = explodeTo;
    for (const [pn, list] of Object.entries(objs)) { const v = byPn[pn].explode;
      list.forEach(({ obj, home }) => { obj.position.set(home.x + v[0] * explode, home.y + v[1] * explode, home.z + v[2] * explode); }); }
    if (was !== explode > 0.25) paint();
  }
  if (fly && fly.t < 1) { fly.t = Math.min(1, fly.t + Math.min(raw, 0.25) * 1.6); step(1 - (1 - fly.t) ** 3); }
  controls.update();
  renderer.setScissorTest(false); renderer.clear(); renderer.render(scene, camera);
  if (mpts.length === 2) { v3.copy(mpts[0]).add(mpts[1]).multiplyScalar(0.5).project(camera);
    const el = $('mlabel'); el.style.left = `${(v3.x + 1) / 2 * stage.clientWidth}px`; el.style.top = `${(1 - v3.y) / 2 * stage.clientHeight}px`; }
  // triad: bottom-left on wide stages, top-right on phones
  const s = 84, w = stage.clientWidth, h = stage.clientHeight, wide = w >= 760;
  const x = wide ? 14 : w - s - 10, y = wide ? 14 : h - s - 10;
  triCam.position.copy(camera.position).sub(controls.target).setLength(5); triCam.up.copy(camera.up); triCam.lookAt(0, 0, 0);
  renderer.setViewport(x, y, s, s); renderer.setScissor(x, y, s, s); renderer.setScissorTest(true); renderer.clearDepth();
  renderer.render(tri, triCam);
  renderer.setViewport(0, 0, w, h); renderer.setScissorTest(false);
}
readTheme();
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', readTheme);
new MutationObserver(readTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
applySection();
load(REV); loop();
window.__saltback = { partBox, objs, cam: () => camera, controls };   // for automated checks
