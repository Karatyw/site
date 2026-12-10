import "./style.css";

const API_BASE = (import.meta.env.VITE_API_BASE || (import.meta.env.DEV ? "http://localhost:8080" : "")).replace(/\/$/, "");
const API = p => {
  if (!API_BASE) throw new Error("Backend URL is not configured");
  return API_BASE + p;
};
const validImage = (name, path) => SUPPORTED.includes(name) &&
  (path === "/images/" + name + ".png" || path === "/images/" + name + ".jpg");
async function request(path, options = {}, parentSignal) {
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (parentSignal?.aborted) cancel();
  else parentSignal?.addEventListener("abort", cancel, {once:true});
  const timer = setTimeout(cancel, 15000);
  try {
    const r = await fetch(API(path), {...options, signal: controller.signal, cache: "no-store"});
    if (!r.ok) throw new Error("API " + r.status);
    return await r.json();
  } finally {
    clearTimeout(timer);
    parentSignal?.removeEventListener("abort", cancel);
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
  session: null,
  calibration: null,
  generation: 0,
  retryAt: 0,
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

          <div class="hint">Кадры камеры отправляются на сервер для распознавания. Приложение не сохраняет кадры на сервере. MediaPipe может обрабатывать технические метрики; включай камеру только если согласен с обработкой.</div>
          <div class="hint" id="status" role="status" aria-live="polite">
            Нажми «Включить», разреши камеру, потом держи жест чуть-чуть.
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
              <div class="kpiLabel">Оценка распознавания</div>
              <div class="kpiValue" id="conf">—</div>
            </div>
          </div>

          <div class="hint">
            Если основная камера не включается, открой сайт по HTTPS и попробуй ещё раз.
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
          После калибровки точность для этого жеста обычно лучше именно под твою руку.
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
  try {
    const data = await request("/api/gestures");
    state.gestures = Array.isArray(data) ? data.filter(g => g && validImage(g.name,g.imageUrl)) : [];
  } catch {
    state.gestures = [];
    setStatus("Сервер недоступен. Проверь подключение и обнови страницу.");
  }
}

function renderGallery(){
  const gal = document.getElementById("gallery");
  gal.innerHTML = "";
  const byName = new Map(state.gestures.map(g => [g.name, g]));
  for (const name of SUPPORTED){
    const info = byName.get(name) || { name, imageUrl: null };
    const wrap = document.createElement("div");
    wrap.className = "gCard";
    const src = validImage(name, info.imageUrl) ? API(info.imageUrl) : "";
    wrap.innerHTML = `
      <img class="gThumb" alt="${name}" src="${src}" />
      <div class="gBody">
        <div class="gName">${name}</div>
        <div class="gMeta">${friendly(name)}</div>
        <div class="gActions">
          <button class="ghost" data-calib="${name}">Калибровать</button>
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
  state.calibTarget = target || "OK";
  const modal = document.getElementById("modal");
  modal.classList.add("show");

  const sel = document.getElementById("calibSel");
  sel.innerHTML = "";
  for (const g of SUPPORTED){
    const opt = document.createElement("option");
    opt.value = g;
    opt.textContent = g;
    sel.appendChild(opt);
  }
  sel.value = state.calibTarget;
  document.getElementById("bar").style.width = "0%";
  sel.onchange = () => state.calibTarget = sel.value;
}

function closeCalib(){ state.calibration?.abort(); document.getElementById("modal").classList.remove("show"); }

function captureBlob(video, canvas){
  if (!video.videoWidth || !video.videoHeight || video.readyState < 2) return Promise.resolve(null);
  const ratio = Math.min(1, 640 / Math.max(video.videoWidth,video.videoHeight));
  canvas.width = Math.round(video.videoWidth * ratio);
  canvas.height = Math.round(video.videoHeight * ratio);
  canvas.getContext("2d").drawImage(video,0,0,canvas.width,canvas.height);
  return new Promise(res => canvas.toBlob(res,"image/jpeg",0.65));
}

async function startCamera(mode){
  stopCamera();
  const generation = state.generation;
  const video = document.getElementById("video");
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("Camera requires HTTPS");
  const stream = await navigator.mediaDevices.getUserMedia({
    audio:false,video:{facingMode:{ideal:mode},width:{ideal:640},height:{ideal:480}}
  });
  if (generation !== state.generation) {
    stream.getTracks().forEach(t=>t.stop());
    throw new Error("Camera cancelled");
  }
  state.stream = stream;
  state.session = new AbortController();
  video.srcObject = stream;
  try { await video.play(); } catch(e) { stopCamera(); throw e; }
  if (generation !== state.generation) throw new Error("Camera cancelled");
  setChip("Камера: работает (" + (mode === "user" ? "фронтальная" : "основная") + ")", "ok");
}

function stopCamera(){
  state.generation++;
  state.retryAt = 0;
  state.session?.abort();
  state.calibration?.abort();
  state.session = null;
  if (state.loop){ clearInterval(state.loop); state.loop = null; }
  if (state.stream){ state.stream.getTracks().forEach(t=>t.stop()); state.stream = null; }
  const video = document.getElementById("video");
  if (video) video.srcObject = null;
  stable = {last:null,same:0,shown:null};
  state.lastShown = null;
  setResult(null,0,null);
  setChip("Камера: не запущена","warn");
}

function loopDelay(){
  if (state.speed === "eco") return 360;
  if (state.speed === "turbo") return 140;
  return 220;
}

function setResult(gesture, confidence, imageUrl){
  document.getElementById("raw").textContent = gesture || "—";
  document.getElementById("conf").textContent = gesture ? confLabel(confidence) : "—";
  document.getElementById("shownPill").textContent = "Показано: " + (gesture || "—");
  const img = document.getElementById("img");
  if (validImage(gesture,imageUrl)) img.src = API(imageUrl);
  else img.removeAttribute("src");
}

let stable = {last:null,same:0,shown:null};
function stabilize(raw){
  if (!raw) { stable = {last:null,same:0,shown:null}; return null; }
  if (raw === stable.last) stable.same++;
  else { stable.last = raw; stable.same = 1; stable.shown = null; }
  if (stable.same >= 3) stable.shown = raw;
  return stable.shown;
}

async function sendFrame(path, signal){
  const blob = await captureBlob(document.getElementById("video"),document.getElementById("canvas"));
  if (!blob || signal?.aborted) return null;
  return request(path, {method:"POST",body:blob,
    headers:{"Content-Type":"image/jpeg","X-Profile":JSON.stringify(state.profile || {})}},signal);
}

async function predictOnce(){
  if (!state.stream || state.busy || state.calibrating || Date.now() < state.retryAt) return;
  state.busy = true;
  const session = state.session;
  try {
    const data = await sendFrame("/api/predict",session.signal);
    if (!data || session.signal.aborted || state.calibrating) return;
    const raw = SUPPORTED.includes(data.gesture) ? data.gesture : null;
    const gesture = stabilize(raw);
    const confidence = Number.isFinite(data.confidence) ? data.confidence : 0;
    setResult(gesture,confidence,gesture === raw ? data.imageUrl : null);
    if (gesture && gesture !== state.lastShown) {
      historyPush({gesture,note:friendly(gesture),when:"только что",kind:confidence >= 0.80 ? "ok":"warn"});
    }
    state.lastShown = gesture;
    setStatus("Готово. Покажи жест рукой.");
  } catch {
    if (!session.signal.aborted) {
      state.retryAt = Date.now() + 1500;
      stable = {last:null,same:0,shown:null};
      state.lastShown = null;
      setResult(null,0,null);
      setStatus("Сервер недоступен или перегружен. Повторяю запрос.");
    }
  } finally { state.busy = false; }
}

async function startLoop(){
  if (state.loop) clearInterval(state.loop);
  state.loop = setInterval(predictOnce,loopDelay());
}

async function doCalibrate(){
  if (!state.stream) { setStatus("Сначала включи камеру."); return; }
  if (state.calibrating) return;
  state.calibrating = true;
  const controller = new AbortController();
  state.calibration = controller;
  const bar = document.getElementById("bar");
  const target = state.calibTarget;
  const previous = state.profile;
  let accepted = 0;
  bar.style.width = "0%";
  setStatus("Калибровка: держи жест спокойно.");
  try {
    // Start a fresh template; restore the previous profile if interrupted.
    const fresh = {...previous};
    delete fresh[target];
    state.profile = fresh;
    for (let attempts=0; attempts<60 && accepted<22; attempts++){
      if (controller.signal.aborted || !state.stream) throw new Error("Cancelled");
      const data = await sendFrame("/api/calibrate?gesture="+encodeURIComponent(target),controller.signal);
      if (controller.signal.aborted) throw new Error("Cancelled");
      if (data?.accepted && data.profile) {
        state.profile = data.profile;
        accepted++;
        bar.style.width = Math.round(accepted/22*100)+"%";
      }
      await new Promise(res=>setTimeout(res,160));
    }
    if (accepted < 22) throw new Error("Not enough valid samples");
    saveProfile(state.profile);
    setStatus("Калибровка завершена. Попробуй жест ещё раз.");
    historyPush({gesture:"КАЛИБРОВКА",note:"обновлено для "+target,when:"только что",kind:"ok"});
  } catch {
    state.profile = previous;
    bar.style.width = "0%";
    if (state.stream) setStatus("Калибровка прервана. Проверь положение руки и повтори.");
  } finally {
    state.calibration = null;
    state.calibrating = false;
    stable = {last:null,same:0,shown:null};
  }
}

function resetProfile(){
  if (state.calibrating) return;
  saveProfile({});
  historyPush({ gesture: "СБРОС", note: "калибровка очищена", when: "только что", kind: "warn" });
}

function scrubDigits(){
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())){
    if (!node.nodeValue) continue;
    node.nodeValue = node.nodeValue.replace(/[1-9]/g, "");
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
      stopBtn.disabled = true;
      startBtn.disabled = false;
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
  window.addEventListener("pagehide",stopCamera);
}

init();
