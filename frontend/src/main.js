import "./style.css";

const API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");
const API = (p) => `${API_BASE}${p}`;
const CALIBRATABLE = new Set(["OK", "THUMBS_UP", "THUMBS_DOWN"]);
let session = 0;
let pending = null;
async function request(path, options = {}) {
  const controller = new AbortController();
  const parent = options.signal;
  const abort = () => controller.abort();
  if (parent?.aborted) abort();
  parent?.addEventListener("abort", abort, {once:true});
  const timer = setTimeout(abort, 12000);
  try {
    const r = await fetch(API(path), {...options, signal: controller.signal});
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
  } finally {
    clearTimeout(timer);
    parent?.removeEventListener("abort", abort);
  }
}

const SUPPORTED = [
  "OPEN_PALM",
  "FIST",
  "THUMBS_UP",
  "THUMBS_DOWN",
  "PEACE",
  "OK",
  "ROCK",
  "SHAKA",
  "ILY",
  "POINT",
];

const UI = { app: document.getElementById("app") };

const state = {
  stream: null,
  loop: null,
  busy: false,
  lastShown: null,
  profile: loadProfile(),
  gestures: [],
  history: [],
  mode: "user",
  speed: "balanced",
  calibrating: false,
  calibTarget: "OK",
  calibProgress: 0,
};

function loadProfile(){
  try{
    const raw = localStorage.getItem("gesture_profile");
    if (!raw) return {};
    const obj = JSON.parse(raw);
    return (obj && typeof obj === "object") ? obj : {};
  } catch { return {}; }
}
function saveProfile(p){
  state.profile = p || {};
  try{ localStorage.setItem("gesture_profile", JSON.stringify(state.profile)); } catch {}
}

function confLabel(conf){
  if (!conf) return "неуверенно";
  if (conf >= 0.86) return "очень уверенно";
  if (conf >= 0.80) return "уверенно";
  if (conf >= 0.72) return "примерно";
  return "неуверенно";
}

function speedLabel(s){
  if (s === "eco") return "эконом";
  if (s === "turbo") return "турбо";
  return "баланс";
}

function friendly(name){
  const map = {
    "OPEN_PALM":"открытая ладонь",
    "FIST":"кулак",
    "THUMBS_UP":"палец вверх",
    "THUMBS_DOWN":"палец вниз",
    "PEACE":"две пальца",
    "OK":"окей",
    "ROCK":"рок",
    "SHAKA":"шака",
    "ILY":"я люблю тебя",
    "POINT":"указание",
  };
  return map[name] || "жест";
}

function makeLayout(){
  UI.app.innerHTML = `
  <div class="container">
    <header>
      <div>
        <h1>Gesture Studio</h1>
        <div class="sub">
          Камера → распознавание → картинка. Есть калибровка, история, галерея и настройки.
          <span class="pill" style="display:inline-flex; margin-left:8px;">Без цифр на экране</span>
        </div>
      </div>
      <div class="chips">
        <div class="chip"><span id="dot" class="dot warn"></span><span id="camStat">Камера: не запущена</span></div>
        <div class="chip"><span class="dot ok"></span><span>Подсказка: задняя камера лучше видит жесты</span></div>
      </div>
    </header>

    <div class="grid">
      <div class="card">
        <div class="cardHeader">
          <div class="cardTitle">Камера</div>
          <div class="pill" id="speedPill">Скорость: ${speedLabel(state.speed)}</div>
        </div>
        <div class="content">
          <div class="controls">
            <div class="row">
              <select id="modeSel" aria-label="camera">
                <option value="user">Фронтальная</option>
                <option value="environment">Основная</option>
              </select>
              <select id="speedSel" aria-label="speed">
                <option value="eco">Эконом</option>
                <option value="balanced">Баланс</option>
                <option value="turbo">Турбо</option>
              </select>
            </div>
            <div class="row">
              <button class="primary" id="startBtn">Включить</button>
              <button class="danger" id="stopBtn" disabled>Остановить</button>
              <button class="ghost" id="calibBtn">Калибровка</button>
            </div>
          </div>

          <div style="height:12px"></div>

          <div class="videoWrap">
            <video id="video" autoplay playsinline muted></video>
          </div>
          <canvas id="canvas" class="canvas"></canvas>

          <div class="hint" id="status">
            При включении камеры отдельные JPEG-кадры отправляются на сервер для распознавания. Кадры не сохраняются приложением. Нажимая «Включить», ты разрешаешь эту обработку.
          </div>
        </div>
      </div>

      <div class="card">
        <div class="cardHeader">
          <div class="cardTitle">Результат</div>
          <div class="pill" id="shownPill">Показано: —</div>
        </div>
        <div class="content">
          <img id="img" class="img" alt="gesture" src="" />
          <div class="kpi">
            <div class="kpiItem">
              <div class="kpiLabel">Распознано</div>
              <div class="kpiValue" id="raw">—</div>
            </div>
            <div class="kpiItem">
              <div class="kpiLabel">Уверенность</div>
              <div class="kpiValue" id="conf">—</div>
            </div>
          </div>

          <div class="hint">
            Оценка уверенности приблизительная. Если основная камера не включается, открой сайт по HTTPS и попробуй ещё раз.
          </div>

          <div class="card" style="margin-top:12px;">
            <div class="cardHeader">
              <div class="cardTitle">История</div>
              <div class="pill">Запоминание включено</div>
            </div>
            <div class="content">
              <div class="history" id="history"></div>
            </div>
          </div>

        </div>
      </div>
    </div>

    <div class="card" style="margin-top:14px;">
      <div class="cardHeader">
        <div class="cardTitle">Галерея жестов</div>
        <div class="pill">Нажми «Калибровать» рядом с жестом</div>
      </div>
      <div class="content">
        <div class="gallery" id="gallery"></div>
        <div class="footerNote">
          Фото берутся с backend (/images). На backend есть скрипт для скачивания настоящих фото.
        </div>
      </div>
    </div>
  </div>

  <div class="modal" id="modal">
    <div class="modalCard">
      <div class="modalHeader">
        <div class="modalTitle">Калибровка</div>
        <div class="row">
          <button class="ghost" id="closeModal">Закрыть</button>
        </div>
      </div>
      <div class="modalBody">
        <div class="small">
          Выбери жест, наведи руку в кадр и нажми «Начать». Держи жест спокойно, пока полоска заполняется.
        </div>
        <div style="height:10px"></div>
        <div class="row" style="justify-content:space-between;">
          <select id="calibSel" aria-label="gesture"></select>
          <div class="row">
            <button class="primary" id="calibStart">Начать</button>
            <button class="danger" id="calibReset">Сброс</button>
          </div>
        </div>
        <div class="progress"><div class="bar" id="bar"></div></div>
        <div class="footerNote">
          Калибровка доступна для OK и жестов с большим пальцем. Оценка уверенности является эвристической.
        </div>
      </div>
    </div>
  </div>
  `;

  document.getElementById("modeSel").value = state.mode;
  document.getElementById("speedSel").value = state.speed;
}

function setChip(status, kind){
  const dot = document.getElementById("dot");
  const camStat = document.getElementById("camStat");
  dot.className = `dot ${kind || "warn"}`;
  camStat.textContent = status;
}

function setStatus(t){ document.getElementById("status").textContent = t; }

function historyPush(item){
  state.history.unshift(item);
  if (state.history.length > 18) state.history.pop();
  renderHistory();
}

function renderHistory(){
  const box = document.getElementById("history");
  box.innerHTML = "";
  for (const h of state.history){
    const el = document.createElement("div");
    el.className = "hItem";
    el.innerHTML = `
      <div class="hLeft">
        <span class="badgeDot ${h.kind}"></span>
        <div class="hText">
          <div class="hTitle">${h.gesture}</div>
          <div class="hSub">${h.note}</div>
        </div>
      </div>
      <div class="pill">${h.when}</div>
    `;
    box.appendChild(el);
  }
  if (!state.history.length){
    const empty = document.createElement("div");
    empty.className = "hint";
    empty.textContent = "Пока пусто. Включи камеру и покажи жест.";
    box.appendChild(empty);
  }
}

async function fetchGestures(){
  try{
    const data = await request("/api/gestures");
    state.gestures = Array.isArray(data) ? data : [];
  } catch {
    state.gestures = [];
    setStatus("Сервер недоступен. Проверьте подключение.");
  }
}

function safeImage(name, path) {
  if (!SUPPORTED.includes(name) || ![`/images/${name}.png`, `/images/${name}.jpg`].includes(path)) return null;
  return API(path);
}
function renderGallery(){
  const gal = document.getElementById("gallery");
  gal.innerHTML = "";
  const byName = new Map(state.gestures.map(g => [g.name, g]));
  for (const name of SUPPORTED){
    const info = byName.get(name) || { name, imageUrl: null };
    const wrap = document.createElement("div");
    wrap.className = "gCard";
    const src = safeImage(name, info.imageUrl) || "";
    wrap.innerHTML = `
      <img class="gThumb" alt="${name}" src="${src}" />
      <div class="gBody">
        <div class="gName">${name}</div>
        <div class="gMeta">${friendly(name)}</div>
        <div class="gActions">
          <button class="ghost" data-calib="${name}" ${CALIBRATABLE.has(name) ? "" : "disabled"}>Калибровать</button>
        </div>
      </div>
    `;
    gal.appendChild(wrap);
  }
  gal.querySelectorAll("button[data-calib]").forEach(btn => {
    btn.addEventListener("click", () => openCalib(btn.getAttribute("data-calib")));
  });
}

function openCalib(target){
  state.calibTarget = CALIBRATABLE.has(target) ? target : "OK";
  const modal = document.getElementById("modal");
  modal.classList.add("show");

  const sel = document.getElementById("calibSel");
  sel.innerHTML = "";
  for (const g of CALIBRATABLE){
    const opt = document.createElement("option");
    opt.value = g;
    opt.textContent = g;
    sel.appendChild(opt);
  }
  sel.value = state.calibTarget;
  document.getElementById("bar").style.width = "0%";
  sel.onchange = () => state.calibTarget = sel.value;
}

function closeCalib(){ if (state.calibrating) pending?.abort(); document.getElementById("modal").classList.remove("show"); }

function captureBlob(video, canvas){
  if (!video.videoWidth || !video.videoHeight) return Promise.resolve(null);
  const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
  const w = Math.max(1, Math.round(video.videoWidth * scale));
  const h = Math.max(1, Math.round(video.videoHeight * scale));
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(video, 0, 0, w, h);
  return new Promise((res) => canvas.toBlob(res, "image/jpeg", 0.7));
}

async function startCamera(mode){
  stopCamera();
  const constraints = {
    audio: false,
    video: {
      facingMode: { ideal: mode },
      width: { ideal: 1280 },
      height: { ideal: 720 }
    }
  };
  const video = document.getElementById("video");
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("HTTPS required");
  const current = session;
  const stream = await navigator.mediaDevices.getUserMedia(constraints);
  if (current !== session) { stream.getTracks().forEach(t=>t.stop()); throw new Error("Cancelled"); }
  state.stream = stream;
  video.srcObject = stream;
  try { await video.play(); } catch (err) { stopCamera(); throw err; }
  setChip(`Камера: работает (${mode === "user" ? "фронтальная" : "основная"})`, "ok");
}

function stopCamera(){
  session += 1;
  pending?.abort();
  pending = null;
  state.busy = false;
  state.calibrating = false;
  stable = { last: null, same: 0, shown: null };
  state.lastShown = null;
  setResult(null, 0, null);
  if (state.loop){ clearInterval(state.loop); state.loop = null; }
  if (state.stream){
    state.stream.getTracks().forEach(t => t.stop());
    state.stream = null;
  }
  const video = document.getElementById("video");
  if (video) video.srcObject = null;
  setChip("Камера: не запущена", "warn");
}

function loopDelay(){
  if (state.speed === "eco") return 360;
  if (state.speed === "turbo") return 140;
  return 220;
}

function setResult(gesture, confidence, imageUrl){
  const raw = document.getElementById("raw");
  const conf = document.getElementById("conf");
  const pill = document.getElementById("shownPill");
  const img = document.getElementById("img");

  raw.textContent = gesture || "—";
  conf.textContent = confLabel(confidence);
  pill.textContent = `Показано: ${gesture || "—"}`;

  const nextSrc = safeImage(gesture, imageUrl);
  if (!nextSrc) { img.removeAttribute("src"); img.classList.remove("fade"); return; }
  if (gesture && nextSrc){
    if (img.getAttribute("src") !== nextSrc){
      img.setAttribute("src", nextSrc);
    }
  }
}

let stable = { last: null, same: 0, shown: null };
function stabilize(raw){
  if (!raw) { stable.last = null; stable.same = 0; stable.shown = null; return null; }
  if (raw === stable.last) stable.same += 1;
  else { stable.last = raw; stable.same = 1; }
  return stable.same >= 3 ? stable.shown = raw : null;
}

async function predictOnce(){
  if (!state.stream || state.busy || state.calibrating) return;
  state.busy = true;
  const current = session;
  const controller = new AbortController();
  pending = controller;
  try {
    const blob = await captureBlob(document.getElementById("video"), document.getElementById("canvas"));
    if (!blob || current !== session) return;
    const fd = new FormData();
    fd.append("file", blob, "frame.jpg");
    const data = await request("/api/predict", {method:"POST", body:fd, headers:{"X-Profile":JSON.stringify(state.profile || {})}, signal:controller.signal});
    if (current !== session || state.calibrating) return;
    const raw = SUPPORTED.includes(data.gesture) ? data.gesture : null;
    const gesture = stabilize(raw);
    const confidence = gesture ? data.confidence : 0;
    setResult(gesture, confidence, gesture ? data.imageUrl : null);
    setStatus("Готово. Покажи жест рукой.");
    if (gesture && gesture !== state.lastShown) {
      historyPush({gesture, note:friendly(gesture), when:"только что", kind:confidence >= 0.80 ? "ok" : "warn"});
    }
    state.lastShown = gesture;
  } catch {
    if (current === session && !controller.signal.aborted) setStatus("Сервер занят или недоступен. Повторяю запрос.");
  } finally {
    if (current === session && pending === controller) { pending = null; state.busy = false; }
  }
}

async function startLoop(){
  if (state.loop) clearInterval(state.loop);
  state.loop = setInterval(predictOnce, loopDelay());
}

async function doCalibrate(){
  if (!state.stream || state.calibrating || state.busy) {
    setStatus("Включи камеру и повтори калибровку.");
    if (!state.stream || state.calibrating) return;
  }
  if (!CALIBRATABLE.has(state.calibTarget)) return;
  pending?.abort();
  state.calibrating = true;
  const current = session;
  const controller = new AbortController();
  pending = controller;
  const bar = document.getElementById("bar");
  const target = state.calibTarget;
  let accepted = 0;
  let profile = {...state.profile};
  bar.style.width = "0%";
  setStatus("Калибровка: держи жест спокойно.");
  try {
    for (let attempt=0; attempt<60 && accepted<22; attempt++){
      if (current !== session || controller.signal.aborted) return;
      const blob = await captureBlob(document.getElementById("video"), document.getElementById("canvas"));
      if (!blob) break;
      const fd = new FormData();
      fd.append("file", blob, "frame.jpg");
      const data = await request(`/api/calibrate?gesture=${encodeURIComponent(target)}`, {method:"POST", body:fd, headers:{"X-Profile":JSON.stringify(profile)}, signal:controller.signal});
      if (current !== session || controller.signal.aborted) return;
      if (data.accepted && data.profile) { profile=data.profile; accepted++; }
      bar.style.width = `${accepted/22*100}%`;
      await new Promise(res => setTimeout(res, 220));
    }
    if (current !== session || controller.signal.aborted) return;
    if (accepted !== 22) { setStatus("Недостаточно подходящих кадров. Повтори калибровку."); return; }
    saveProfile(profile);
    setStatus("Калибровка завершена.");
    historyPush({gesture:"КАЛИБРОВКА", note:`обновлено для ${target}`, when:"только что", kind:"ok"});
  } catch {
    if (current === session && !controller.signal.aborted) setStatus("Калибровка не удалась.");
  } finally {
    if (current === session && pending === controller) {
      pending=null; state.calibrating=false; state.busy=false;
    }
  }
}

function resetProfile(){
  if (state.calibrating) pending?.abort();
  saveProfile({});
  historyPush({ gesture: "СБРОС", note: "калибровка очищена", when: "только что", kind: "warn" });
}

function scrubDigits(){
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())){
    if (!node.nodeValue) continue;
    node.nodeValue = node.nodeValue.replace(/[0-9]/g, "");
  }
}

async function init(){
  makeLayout();
  await fetchGestures();
  renderGallery();
  renderHistory();

  const startBtn = document.getElementById("startBtn");
  const stopBtn = document.getElementById("stopBtn");
  const calibBtn = document.getElementById("calibBtn");
  const modeSel = document.getElementById("modeSel");
  const speedSel = document.getElementById("speedSel");
  const speedPill = document.getElementById("speedPill");

  startBtn.addEventListener("click", async () => {
    startBtn.disabled = true;
    modeSel.disabled = true;
    speedSel.disabled = true;
    setStatus("Запрашиваю доступ к камере…");
    try{
      state.mode = modeSel.value;
      await startCamera(state.mode);
      stopBtn.disabled = false;
      modeSel.disabled = false;
      speedSel.disabled = false;
      setStatus("Готово. Покажи жест рукой.");
      await startLoop();
    } catch {
      setStatus("Не удалось включить камеру. Проверь разрешение браузера.");
      startBtn.disabled = false;
      modeSel.disabled = false;
      speedSel.disabled = false;
    }
  });

  stopBtn.addEventListener("click", () => {
    stopCamera();
    stopBtn.disabled = true;
    startBtn.disabled = false;
    setStatus("Остановлено.");
  });

  modeSel.addEventListener("change", async () => {
    state.mode = modeSel.value;
    if (!state.stream) return;
    setStatus("Переключаю камеру…");
    modeSel.disabled = true;
    try{
      await startCamera(state.mode);
      await startLoop();
      setStatus("Готово. Покажи жест рукой.");
    } catch {
      setStatus("Не удалось переключить камеру.");
    } finally {
      modeSel.disabled = false;
    }
  });

  speedSel.addEventListener("change", async () => {
    state.speed = speedSel.value;
    speedPill.textContent = `Скорость: ${speedLabel(state.speed)}`;
    if (state.stream) await startLoop();
  });

  calibBtn.addEventListener("click", () => openCalib(state.calibTarget));

  document.getElementById("closeModal").addEventListener("click", closeCalib);
  document.getElementById("modal").addEventListener("click", (e) => {
    if (e.target && e.target.id === "modal") closeCalib();
  });
  document.getElementById("calibStart").addEventListener("click", doCalibrate);
  document.getElementById("calibReset").addEventListener("click", resetProfile);

  setResult(null, 0, null);
  scrubDigits();
}

window.addEventListener("pagehide", stopCamera);
init();
