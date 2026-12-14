let lastCaptureFolder = "";

function addLog(message, kind = "info") {
  const stream = document.getElementById("logStream");
  const row = document.createElement("div");
  row.className = "stream-item";

  const text = document.createElement("span");
  text.textContent = message;
  if (kind === "accent") text.className = "tag-accent";

  const time = document.createElement("span");
  time.className = "tag-muted";
  time.textContent = new Date().toLocaleTimeString();

  row.appendChild(text);
  row.appendChild(time);
  stream.prepend(row);
}

function updateStats(stats) {
  document.getElementById("statStatus").textContent = stats.status;
  document.getElementById("statFiles").textContent = stats.files;
  document.getElementById("statWasm").textContent = stats.wasm;
  document.getElementById("statScripts").textContent = stats.scripts;
  const mb = (stats.bytes / (1024 * 1024)).toFixed(2);
  document.getElementById("statSize").textContent = `${mb} MB`;

  if (stats.output_path) {
    lastCaptureFolder = stats.output_path;
  }
}

function setRunningState(running) {
  document.getElementById("mainStartBtn").disabled = running;
  document.getElementById("sideStartBtn").disabled = running;
  const stopBtn = document.getElementById("stopBtn");
  if (running) {
    stopBtn.classList.remove("hidden");
  } else {
    stopBtn.classList.add("hidden");
  }
}

async function startCapture() {
  const url = document.getElementById("urlInput").value.trim();
  if (!url) {
    addLog("Digite uma URL antes de extrair.", "accent");
    return;
  }
  const waitSec = parseInt(document.getElementById("waitInput").value, 10) || 25;
  const deepCrawl = document.getElementById("deepCrawlInput").checked;

  setRunningState(true);
  await window.pywebview.api.start_capture(url, waitSec, deepCrawl);
}

async function stopCapture() {
  await window.pywebview.api.stop_capture();
}

function onCaptureFinished(result) {
  setRunningState(false);
  if (result && result.folder) {
    lastCaptureFolder = result.folder;
    document.getElementById("playOfflineBtn").disabled = false;
  }
  loadHistory();
}

async function launchLastOffline() {
  if (!lastCaptureFolder) return;
  await window.pywebview.api.open_offline(lastCaptureFolder);
}

async function openCapturesFolder() {
  await window.pywebview.api.open_base_folder();
}

async function loadHistory() {
  const list = await window.pywebview.api.list_captures();
  const container = document.getElementById("view-history");
  container.innerHTML = "";

  if (!list.length) {
    container.innerHTML = `<div class="stream-item"><span class="tag-muted">Nenhuma captura salva ainda.</span></div>`;
    return;
  }

  list.forEach(item => {
    const row = document.createElement("div");
    row.className = "stream-item";
    row.innerHTML = `
      <div>
        <div style="font-weight:700;">${item.name}</div>
        <div class="tag-muted">${item.files} arquivos</div>
      </div>
      <button class="btn-outline-pill" onclick="window.pywebview.api.open_offline('${item.path.replace(/\\/g, "\\\\")}')">Rodar</button>
    `;
    container.appendChild(row);
  });
}

function switchView(viewName) {
  const cap = document.getElementById("view-capture");
  const hist = document.getElementById("view-history");
  if (viewName === "capture") {
    cap.classList.remove("hidden");
    hist.classList.add("hidden");
  } else {
    cap.classList.add("hidden");
    hist.classList.remove("hidden");
    loadHistory();
  }
}

window.addEventListener("pywebviewready", () => {
  loadHistory();
});
