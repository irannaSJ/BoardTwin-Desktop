let currentMode = "DEMO";

function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.style.display = "block";
  setTimeout(() => { t.style.display = "none"; }, 3500);
}

function showProbe(item) {
  document.getElementById("probe-content").innerHTML = `
    <div class="probe-row"><strong>Channel:</strong> ${item.ch} (${item.pin}) — <span class="status ${item.status}">${item.status}</span> (${item.detail})</div>
    <div class="probe-row"><strong>Op-Amp Stage:</strong> ${item.opamp || "N/A"}</div>
    <div class="probe-row"><strong>ADC Input:</strong> ${item.adc_pin || "N/A"}</div>
    <div class="probe-row"><strong>Components to Probe:</strong> ${item.probe || "N/A"}</div>
  `;
}

async function loadBoards() {
  const boards = await window.pywebview.api.get_boards();
  const sel = document.getElementById("board-select");
  sel.innerHTML = "";
  boards.forEach(b => {
    const opt = document.createElement("option");
    opt.value = b.id;
    opt.textContent = b.name;
    sel.appendChild(opt);
  });
}

async function refreshPorts(selectedPort = null) {
  const ports = await window.pywebview.api.get_ports();
  const sel = document.getElementById("port-select");
  const prev = selectedPort || sel.value;
  sel.innerHTML = "";

  if (!ports.length) {
    const opt = document.createElement("option");
    opt.value = prev || "COM7";
    opt.textContent = (prev || "COM7") + " (manual / not detected)";
    sel.appendChild(opt);
    return;
  }

  ports.forEach(p => {
    const opt = document.createElement("option");
    opt.value = p.device;
    opt.textContent = `${p.device} — ${p.description}`;
    sel.appendChild(opt);
  });

  if (prev && [...sel.options].some(o => o.value === prev)) {
    sel.value = prev;
  }
}

async function changeBoard() {
  const boardId = document.getElementById("board-select").value;
  const info = await window.pywebview.api.select_board(boardId);
  if (info) {
    document.getElementById("board-desc").textContent = info.description || info.name;
    await refreshPorts(info.default_port);
  }
  pollState();
}

async function changePort() {
  const port = document.getElementById("port-select").value;
  await window.pywebview.api.set_port(port);
  pollState();
}

async function toggleMode() {
  const next = currentMode === "LIVE" ? "DEMO" : "LIVE";
  await window.pywebview.api.set_mode(next);
  pollState();
}

async function exportReport() {
  const sn = document.getElementById("serial-input").value.trim();
  const op = document.getElementById("operator-input").value.trim();
  const path = await window.pywebview.api.export_report(sn, op);
  showToast("Saved report: " + path);
}

function renderBanks(banks) {
  const container = document.getElementById("banks-container");
  container.innerHTML = "";
  banks.forEach(bank => {
    const h2 = document.createElement("h2");
    h2.textContent = bank.title;
    container.appendChild(h2);

    const grid = document.createElement("div");
    grid.className = "grid";

    bank.channels.forEach(item => {
      const card = document.createElement("div");
      card.className = "card " + item.status;
      card.onclick = () => showProbe(item);
      const valText = item.status === "OPEN" ? "---" : `${item.temp_c.toFixed(2)} ${item.unit || ""}`;
      card.innerHTML = `
        <div class="card-top">
          <span class="ch-name">${item.ch}</span>
          <span class="pin">${item.pin}</span>
        </div>
        <div class="temp">${valText}</div>
        <div class="meta">ADC ${item.adc} (${item.hex})</div>
        <div class="status ${item.status}">${item.status} · ${item.detail}</div>
      `;
      grid.appendChild(card);
    });

    container.appendChild(grid);
  });
}

async function pollState() {
  try {
    const data = await window.pywebview.api.get_state();
    currentMode = data.mode;

    const conn = document.getElementById("conn-badge");
    const modeBtn = document.getElementById("mode-btn");
    if (data.mode === "DEMO") {
      conn.textContent = "DEMO MODE";
      conn.className = "badge";
      modeBtn.textContent = "Switch to Live";
    } else if (data.connected) {
      conn.textContent = `LIVE · ${data.port} @ ${data.baud}`;
      conn.className = "badge ok";
      modeBtn.textContent = "Switch to Demo";
    } else {
      conn.textContent = "DISCONNECTED";
      conn.className = "badge err";
      modeBtn.textContent = "Switch to Demo";
    }

    document.getElementById("time-badge").textContent = data.last_update;

    const errEl = document.getElementById("err-banner");
    if (data.error && data.mode === "LIVE") {
      errEl.style.display = "block";
      errEl.textContent = `Serial error on ${data.port}: ${data.error}`;
    } else {
      errEl.style.display = "none";
    }

    if (data.banks && data.banks.length) {
      renderBanks(data.banks);
    }

    const logEl = document.getElementById("hex-log");
    if (data.hex_log && data.hex_log.length) {
      logEl.innerHTML = data.hex_log.map(line => `<div>${line}</div>`).join("");
    }
  } catch (e) {
    console.error(e);
  }
}

window.addEventListener("pywebviewready", async () => {
  await loadBoards();
  await refreshPorts();
  pollState();
  setInterval(pollState, 1200);
});