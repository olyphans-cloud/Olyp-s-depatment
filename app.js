(function () {
  "use strict";

  const body = document.body;
  const hamburgerBtn = document.getElementById("hamburgerBtn");
  const menuBackdrop = document.getElementById("menuBackdrop");
  const menuPanel = document.getElementById("menuPanel");
  const pages = Array.from(document.querySelectorAll("[data-page-content]"));
  const AI_MODELS = [
    "opencode/beam-free",
    "opencode/big-pickle",
    "opencode/deepseek-v4.1-flash-free",
    "opencode/flint-v1.1-free",
    "opencode/hy4-flash-free",
    "opencode/iceman-free",
    "opencode/longcat-2.5-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/nemotron-3.5-super-vl-free",
    "opencode/tidepool-alpha-free",
  ];
  const MODEL_LABELS = {
    "opencode/beam-free": "Olyphants 2.1",
    "opencode/big-pickle": "Olyphants 2.2",
    "opencode/deepseek-v4.1-flash-free": "Olyphants 2.3",
    "opencode/flint-v1.1-free": "Olyphants 2.4",
    "opencode/hy4-flash-free": "Olyphants 2.5",
    "opencode/iceman-free": "Olyphants 2.6",
    "opencode/longcat-2.5-free": "Olyphants 2.7",
    "opencode/mimo-v2.6-flash-free": "Olyphants 2.8",
    "opencode/nemotron-3.5-lightning-free": "Olyphants 2.9",
    "opencode/nemotron-3.5-super-vl-free": "Olyphants 2.10",
    "opencode/tidepool-alpha-free": "Olyphants 2.11",
  };
  const DEFAULT_MODEL = "opencode/big-pickle";
  let selectedModel = DEFAULT_MODEL;
  try {
    const saved = localStorage.getItem("olyphants.model");
    if (saved && AI_MODELS.indexOf(saved) !== -1) selectedModel = saved;
  } catch (error) {}
  function applyTheme(theme) {
    const value = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = value;
    document.querySelectorAll("[data-theme-choice]").forEach(function (button) {
      const active = button.dataset.themeChoice === value;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    try {
      localStorage.setItem("olyphants.theme", value);
    } catch (error) {}
  }
  document.querySelectorAll("[data-theme-choice]").forEach(function (button) {
    button.addEventListener("click", function () {
      applyTheme(button.dataset.themeChoice);
    });
  });
  applyTheme(document.documentElement.dataset.theme === "light" ? "light" : "dark");
  const modelPopover = document.getElementById("modelPopover");
  const modelOptions = document.getElementById("modelOptions");
  const modelTriggers = Array.from(document.querySelectorAll("[data-model-trigger]"));
  const projectsView = document.getElementById("projectsView");
  const projectGrid = document.getElementById("projectGrid");
  const workspaceCreateBtn = document.getElementById("workspaceCreateBtn");
  const projectCreateModal = document.getElementById("projectCreateModal");
  const projectCreateInput = document.getElementById("projectCreateInput");
  const projectCreateConfirm = document.getElementById("projectCreateConfirm");
  const projectCreateCancel = document.getElementById("projectCreateCancel");
  const workspaceName = document.getElementById("workspaceName");
  const workspaceStatus = document.getElementById("workspaceStatus");
  const workspacePrompt = document.getElementById("workspacePrompt");
  const workspaceRunBtn = document.getElementById("workspaceRunBtn");
  const workspaceComposeFab = document.getElementById("workspaceComposeFab");
  const workspaceComposeToggle = document.getElementById("workspaceComposeToggle");
  const workspaceComposer = document.getElementById("workspaceComposer");
  const workspaceComposerClose = document.getElementById("workspaceComposerClose");
  const composeAlert = document.getElementById("composeAlert");
  const composerNotice = document.getElementById("composerNotice");
  const composerNoticeText = document.getElementById("composerNoticeText");
  const composerStepBtn = document.getElementById("composerStepBtn");
  const workspaceResult = document.getElementById("workspaceResult");
  const workspaceMedia = document.getElementById("workspaceMedia");
  const telegramToggleBtn = document.getElementById("telegramToggleBtn");
  const telegramLamp = document.getElementById("telegramLamp");
  const telegramPanel = document.getElementById("telegramPanel");
  const telegramWorkspaces = document.getElementById("telegramWorkspaces");
  const danaConnectBtn = document.getElementById("danaConnectBtn");
  const danaLamp = document.getElementById("danaLamp");
  const tiktokToggleBtn = document.getElementById("tiktokToggleBtn");
  const tiktokLamp = document.getElementById("tiktokLamp");
  const tiktokPanel = document.getElementById("tiktokPanel");
  const tiktokStatusText = document.getElementById("tiktokStatusText");
  const tiktokConnectBtn = document.getElementById("tiktokConnectBtn");
  const tiktokDraftBtn = document.getElementById("tiktokDraftBtn");
  const tiktokDirectBtn = document.getElementById("tiktokDirectBtn");
  const tiktokPrivacy = document.getElementById("tiktokPrivacy");
  const tiktokConsent = document.getElementById("tiktokConsent");
  const tiktokResultText = document.getElementById("tiktokResultText");
  let tiktokStatus = null;
  const orchestratorUpdated = document.getElementById("orchestratorUpdated");
  const orchestratorStatus = document.getElementById("orchestratorStatus");
  const orchestratorTasks = document.getElementById("orchestratorTasks");
  const laporanList = document.getElementById("laporanList");
  const laporanReader = document.getElementById("laporanReader");
  const laporanUnread = document.getElementById("laporanUnread");
  const laporanUnreadMenu = document.getElementById("laporanUnreadMenu");
  const laporanRefresh = document.getElementById("laporanRefresh");
  let orchestratorTimer = null;
  let workspaceStateTimer = null;
  let csrfToken = "";
  try {
    const csrfMatch = document.cookie.match(/(?:^|; )csrf=([^;]+)/);
    if (csrfMatch) csrfToken = decodeURIComponent(csrfMatch[1]);
  } catch (error) {
    csrfToken = "";
  }
  let activeProject = null;
  let activeEscalation = null;
  let escalationStepsVisible = false;
  let lastOlypEscalation = "";
  let running = false;
  let telegramStatus = null;
  let danaStatus = null;

  function url(path) {
    return path;
  }

  function displayWorkspaceCode(code) {
    return String(code || "").replace(/^WP-/, "OLYP-") || "OLYP-?";
  }

  function olypStatus(message, bad) {
    document.dispatchEvent(
      new CustomEvent("olyp:status", {
        detail: { text: message, bad: !!bad },
      })
    );
  }

  function olypWorking(active) {
    document.dispatchEvent(
      new CustomEvent("olyp:working", { detail: { active: !!active } })
    );
  }

  function olypEscalation(task, steps) {
    if (!task) {
      if (lastOlypEscalation) {
        lastOlypEscalation = "";
        document.dispatchEvent(
          new CustomEvent("olyp:escalation", { detail: { text: "" } })
        );
      }
      return;
    }
    const signature = [task.id, task.status, escalationSummary(task), !!steps].join("|");
    if (signature === lastOlypEscalation) return;
    lastOlypEscalation = signature;
    document.dispatchEvent(
      new CustomEvent("olyp:escalation", {
        detail: {
          text: escalationSummary(task),
          steps: escalationSteps(task),
          task_id: task.id,
          project_id: task.workspace_id,
        },
      })
    );
  }

  function openOlypTarget(projectId) {
    if (!projectId) return Promise.resolve(false);
    if (activeProject && activeProject.id === projectId) return Promise.resolve(true);
    return postJsonDetailed("/api/workspace/open", { id: projectId }).then(function (result) {
      if (result.status !== 200 || !result.data || !result.data.active) {
        throw new Error("Workspace tidak dapat dibuka.");
      }
      activeProject = result.data.active;
      return true;
    });
  }

  function applyUiConfig(config) {
    const enabled = !!(config && config.workspace_chat_bubble_enabled);
    body.classList.toggle("chat-bubble-enabled", enabled);
    if (workspaceComposeFab) workspaceComposeFab.hidden = !enabled;
  }

  function loadUiConfig() {
    return fetch(url("/api/ui-config"), { credentials: "same-origin" })
      .then(function (response) {
        return response.ok
          ? response.json()
          : { workspace_chat_bubble_enabled: true };
      })
      .then(applyUiConfig)
      .catch(function () {
        applyUiConfig({ workspace_chat_bubble_enabled: true });
      });
  }

  function setPage(page, opts) {
    const samePage = body.dataset.page === page;
    body.dataset.page = page;
    pages.forEach(function (el) {
      el.hidden = el.dataset.pageContent !== page;
    });
    syncOrchestratorPolling();
    if (page === "laporan") loadLaporan();
    // Riwayat internal: setiap halaman (kecuali muka dashboard) dicatat satu entri.
    // Back HP memakai popstate -> kembali ke halaman sebelumnya, tanpa entri duplikat.
    if (page !== "dashboard" && !samePage && !(opts && opts.push === false)) {
      try {
        history.pushState({ olyPage: page }, "", location.pathname + location.search);
      } catch (e) {}
    }
  }

  window.addEventListener("popstate", function (event) {
    if (!(body && body.dataset && body.dataset.page)) return;
    if (event.state && event.state.olyMenu) { openMenu(); return; } // maju ke entri menu: tampilkan menu lagi
    closeMenu();
    if (event.state && event.state.pqMaskot) return; // entri panel maskot: ditangani handler panel
    const prev = event.state && event.state.olyPage;
    setPage(prev || "dashboard", { push: false });
  });

  function setLaporanUnread(count) {
    const value = Math.max(0, Number(count) || 0);
    if (laporanUnread) laporanUnread.textContent = value + " belum terbaca";
    if (laporanUnreadMenu) laporanUnreadMenu.textContent = String(value);
  }

  function loadLaporanStatus() {
    if (!laporanUnreadMenu) return Promise.resolve();
    return fetch(url("/api/laporan/status"), { credentials: "same-origin" })
      .then(handleResponse)
      .then(function (data) { setLaporanUnread(data && data.unread); })
      .catch(function () { setLaporanUnread(0); });
  }

  function renderLaporanList(items) {
    if (!laporanList) return;
    const scrollTop = laporanList.scrollTop;
    const scrollLeft = laporanList.scrollLeft;
    const activeItem = document.activeElement && document.activeElement.closest
      ? document.activeElement.closest(".laporan-item")
      : null;
    const activeName = activeItem && laporanList.contains(activeItem) ? activeItem.dataset.name || "" : "";
    const fragment = document.createDocumentFragment();
    if (!items.length) {
      fragment.appendChild(makeElement("p", "laporan-muted", "Belum ada laporan .md atau .tsv."));
    } else {
      items.forEach(function (item) {
        const row = makeElement("div", "laporan-item" + (item.unread ? " is-new" : ""));
        row.setAttribute("role", "button");
        row.tabIndex = 0;
        row.dataset.name = item.name;
        const name = makeElement("span", "laporan-item-name", item.name);
        const meta = makeElement("span", "laporan-item-meta", item.mtime + " · " + item.size + " B");
        const deleteButton = makeElement("button", "laporan-delete");
        deleteButton.type = "button";
        deleteButton.setAttribute("aria-label", "Hapus dari dasbord");
        deleteButton.title = "Hapus dari dasbord";
        deleteButton.innerHTML = '<svg class="laporan-trash-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"></path><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6"></path><path d="M14 11v6"></path></svg>';
        deleteButton.addEventListener("click", function (event) {
          event.stopPropagation();
          removeLaporanFromDashboard(item.name);
        });
        row.appendChild(name);
        row.appendChild(meta);
        if (item.unread) row.appendChild(makeElement("span", "laporan-new", "BARU"));
        row.appendChild(deleteButton);
        row.addEventListener("click", function () { openLaporan(item.name); });
        row.addEventListener("keydown", function (event) {
          if (event.target !== row || (event.key !== "Enter" && event.key !== " ")) return;
          event.preventDefault();
          openLaporan(item.name);
        });
        fragment.appendChild(row);
      });
    }
    laporanList.replaceChildren(fragment);
    laporanList.scrollTop = scrollTop;
    laporanList.scrollLeft = scrollLeft;
    if (activeName) {
      const buttons = Array.from(laporanList.querySelectorAll(".laporan-item"));
      const active = buttons.find(function (button) { return button.dataset.name === activeName; });
      if (active) active.focus({ preventScroll: true });
    }
  }

  function markLaporanRead(names, all) {
    const path = all ? "/api/laporan/read-all" : "/api/laporan/read";
    return postJsonDetailed(path, all ? {} : { name: names[0] }).then(function (result) {
      if (result.status === 200) setLaporanUnread(result.data.unread);
      return loadLaporan();
    }).catch(function () { return loadLaporan(); });
  }

  function copyLaporan(text, button) {
    const original = button.textContent;
    const finish = function (label) {
      button.textContent = label;
      window.setTimeout(function () { button.textContent = original; }, 1500);
    };
    const fallback = function () {
      const temporary = document.createElement("textarea");
      temporary.value = text;
      temporary.setAttribute("readonly", "");
      temporary.style.position = "fixed";
      temporary.style.opacity = "0";
      document.body.appendChild(temporary);
      temporary.select();
      temporary.setSelectionRange(0, text.length);
      try {
        const copied = document.execCommand("copy");
        finish(copied ? "Tersalin" : "Gagal menyalin");
      } catch (error) {
        finish("Gagal menyalin");
      } finally {
        temporary.remove();
      }
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { finish("Tersalin"); }).catch(fallback);
    } else fallback();
  }

  function removeLaporanFromDashboard(name) {
    return postJsonDetailed("/api/laporan/delete", { name: name }).then(function (result) {
      if (result.status !== 200) return loadLaporan();
      return loadLaporan();
    }).catch(function () { return loadLaporan(); });
  }

  function openLaporan(name) {
    if (!laporanReader) return;
    laporanReader.textContent = "";
    laporanReader.appendChild(makeElement("p", "laporan-muted", "Memuat laporan…"));
    fetch(url("/api/laporan/file?name=" + encodeURIComponent(name)), { credentials: "same-origin" })
      .then(handleResponse)
      .then(function (data) {
        laporanReader.textContent = "";
        laporanReader.appendChild(makeElement("h2", "laporan-title", data.name));
        laporanReader.appendChild(makeElement("p", "laporan-muted", data.mtime + " · read-only · [DISENSOR]"));
        const content = makeElement("pre", "laporan-content", data.content);
        const actions = makeElement("div", "laporan-reader-actions");
        const copyButton = makeElement("button", "laporan-button", "Salin seluruhnya");
        copyButton.type = "button";
        copyButton.addEventListener("click", function () { copyLaporan(content.textContent, copyButton); });
        actions.appendChild(copyButton);
        laporanReader.appendChild(actions);
        laporanReader.appendChild(content);
        return markLaporanRead([name], false);
      })
      .catch(function () {
        laporanReader.textContent = "";
        laporanReader.appendChild(makeElement("p", "laporan-muted", "Laporan tidak dapat dibuka."));
      });
  }

  function loadLaporan() {
    if (!laporanList) return Promise.resolve();
    return fetch(url("/api/laporan/list"), { credentials: "same-origin" })
      .then(handleResponse)
      .then(function (data) {
        const items = Array.isArray(data.items) ? data.items : [];
        renderLaporanList(items);
        setLaporanUnread(data.unread);
      })
      .catch(function () {
        laporanList.textContent = "";
        laporanList.appendChild(makeElement("p", "laporan-muted", "Laporan tidak dapat dimuat."));
      });
  }

  if (laporanRefresh) laporanRefresh.addEventListener("click", loadLaporan);

  function openMenu() {
    menuBackdrop.setAttribute("open", "");
    hamburgerBtn.setAttribute("aria-expanded", "true");
    hamburgerBtn.classList.add("is-open");
    try {
      if (!history.state || !history.state.olyMenu) {
        history.pushState({ olyMenu: true }, "", location.pathname + location.search);
      }
    } catch (e) {}
  }

  function closeMenu() {
    menuBackdrop.removeAttribute("open");
    hamburgerBtn.setAttribute("aria-expanded", "false");
    hamburgerBtn.classList.remove("is-open");
  }

  function cancelMenu() {
    if (menuBackdrop.hasAttribute("open") && history.state && history.state.olyMenu) {
      try { history.back(); return; } catch (e) {}
    }
    closeMenu();
  }

  function handleResponse(response) {
    if (response.status === 401) {
      location.replace("/login");
      return null;
    }
    if (!response.ok) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        throw new Error((data && (data.message || data.error)) || "Permintaan gagal.");
      });
    }
    return response.json();
  }

  function ensureCsrf() {
    if (csrfToken) return Promise.resolve(csrfToken);
    return fetch(url("/api/me"), { credentials: "same-origin" })
      .then(function (response) {
        return response.ok ? response.json() : {};
      })
      .then(function (data) {
        csrfToken = String((data && data.csrf) || "");
        return csrfToken;
      })
      .catch(function () {
        return "";
      });
  }

  function csrfPost(path, options) {
    return ensureCsrf().then(function (token) {
      const init = Object.assign({ method: "POST", credentials: "same-origin" }, options || {});
      init.headers = Object.assign({}, init.headers, { "X-CSRF-Token": token });
      return fetch(url(path), init);
    });
  }

  function postJsonDetailed(path, body) {
    return ensureCsrf().then(function (token) {
      return fetch(url(path), {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": token,
        },
        body: JSON.stringify(body || {}),
      }).then(function (response) {
        if (response.status === 401) {
          location.replace("/login");
          return { status: 401, data: {} };
        }
        return response.json().then(function (data) {
          return { status: response.status, data: data };
        });
      });
    });
  }

  function setBadge(element, label, online) {
    if (!element) return;
    element.classList.toggle("online", Boolean(online));
    element.classList.toggle("offline", !online);
    element.setAttribute("aria-label", label);
  }

  function fetchTelegramStatus() {
    return fetch(url("/api/integration/telegram/status"))
      .then(handleResponse)
      .then(function (data) {
        if (!data) return null;
        telegramStatus = data;
        renderIntegrationStatus();
        renderTelegramWorkspaces();
        return data;
      })
      .catch(function () {
        telegramStatus = {
          available: false,
          configured: false,
          bot_reachable: false,
          listener_running: false,
          workspaces: [],
        };
        renderIntegrationStatus();
        renderTelegramWorkspaces();
        return null;
      });
  }

  function renderIntegrationStatus() {
    if (!telegramLamp) return;
    if (!telegramStatus) {
      telegramLamp.classList.remove("online", "offline");
      telegramLamp.setAttribute("aria-label", "Memeriksa status");
      return;
    }
    telegramLamp.classList.toggle("online", telegramStatus.available === true);
    telegramLamp.classList.toggle("offline", telegramStatus.available !== true);
    telegramLamp.setAttribute(
      "aria-label",
      telegramStatus.available ? "Telegram terhubung" : "Telegram tidak terhubung"
    );
  }

  function fetchDanaStatus() {
    return fetch(url("/api/integration/dana/status"))
      .then(handleResponse)
      .then(function (data) {
        if (!data) return null;
        danaStatus = data;
        renderDanaStatus();
        return data;
      })
      .catch(function () {
        danaStatus = { available: false, configured: false, connected: false };
        renderDanaStatus();
        return null;
      });
  }

  function renderDanaStatus() {
    if (!danaLamp) return;
    if (!danaStatus) {
      danaLamp.classList.remove("online", "offline");
      danaLamp.setAttribute("aria-label", "Memeriksa status");
      return;
    }
    danaLamp.classList.toggle("online", danaStatus.available === true);
    danaLamp.classList.toggle("offline", danaStatus.available !== true);
    danaLamp.setAttribute(
      "aria-label",
      danaStatus.available ? "DANA terhubung" : "DANA tidak terhubung"
    );
  }

  function connectDana() {
    if (!danaConnectBtn || danaConnectBtn.disabled) return;
    danaConnectBtn.disabled = true;
    postJsonDetailed("/api/integration/dana/connect", {})
      .then(function (result) {
        if (result.data && result.data.error) {
          window.alert(result.data.error);
          return;
        }
        if (!result.data || !result.data.url) {
          window.alert("URL otorisasi DANA tidak tersedia.");
          return;
        }
        location.assign(result.data.url);
      })
      .catch(function () {
        window.alert("Koneksi DANA tidak dapat dimulai.");
      })
      .finally(function () {
        danaConnectBtn.disabled = false;
      });
  }

  function renderTiktokStatus() {
    if (!tiktokLamp) return;
    if (!tiktokStatus) {
      tiktokLamp.classList.remove("online", "offline");
      tiktokLamp.setAttribute("aria-label", "Memeriksa status");
      return;
    }
    const online = tiktokStatus.connected === true;
    tiktokLamp.classList.toggle("online", online);
    tiktokLamp.classList.toggle("offline", !online);
    tiktokLamp.setAttribute("aria-label", online ? "TikTok terhubung" : "TikTok tidak terhubung");
    if (tiktokStatusText) {
      let teks = "TikTok belum terhubung";
      if (!tiktokStatus.configured) teks = "TikTok belum dikonfigurasi (Client Key/Secret/Redirect URI kosong)";
      else if (tiktokStatus.connected) teks = "TikTok terhubung" + (tiktokStatus.scopes ? " — " + tiktokStatus.scopes : "");
      tiktokStatusText.textContent = teks;
    }
    if (tiktokConnectBtn) tiktokConnectBtn.disabled = !!tiktokStatus.connected;
    if (tiktokDraftBtn) tiktokDraftBtn.disabled = !tiktokStatus.connected;
    if (tiktokDirectBtn) tiktokDirectBtn.disabled = !tiktokStatus.connected;
  }

  function fetchTiktokStatus() {
    return fetch(url("/api/tiktok/status"))
      .then(handleResponse)
      .then(function (data) {
        if (!data) return null;
        tiktokStatus = data;
        renderTiktokStatus();
        const outcome = new URLSearchParams(location.search).get("tiktok");
        const pesan = {
          connected: "TikTok berhasil dihubungkan.",
          error: "Gagal menghubungkan TikTok.",
          invalid: "Tautan TikTok tidak valid atau kedaluwarsa.",
          not_configured: "TikTok belum dikonfigurasi di server.",
        };
        if (outcome && pesan[outcome] && tiktokResultText) tiktokResultText.textContent = pesan[outcome];
        return data;
      })
      .catch(function () {
        tiktokStatus = { configured: false, connected: false };
        renderTiktokStatus();
        return null;
      });
  }

  function tiktokPost(kind) {
    const btn = kind === "draft" ? tiktokDraftBtn : tiktokDirectBtn;
    if (!btn || btn.disabled) return;
    const urlPath = kind === "draft" ? "/api/tiktok/upload-draft" : "/api/tiktok/post-direct";
    const payload = {};
    if (kind === "direct") {
      payload.privacy_level = tiktokPrivacy ? tiktokPrivacy.value : "SELF_ONLY";
      payload.consent = tiktokConsent ? tiktokConsent.checked : false;
      payload.title = "";
    }
    btn.disabled = true;
    if (tiktokResultText) tiktokResultText.textContent = "Mengirim ke TikTok…";
    postJsonDetailed(urlPath, payload)
      .then(function (result) {
        if (tiktokResultText) {
          tiktokResultText.textContent = result.data && result.data.publish_id
            ? "Terkirim ke TikTok (" + (kind === "draft" ? "draft" : "posting") + "). ID: " + result.data.publish_id
            : ((result.data && result.data.error) || "Gagal mengirim ke TikTok.");
        }
      })
      .catch(function () {
        if (tiktokResultText) tiktokResultText.textContent = "Koneksi TikTok gagal dimulai.";
      })
      .finally(function () {
        btn.disabled = false;
        renderTiktokStatus();
      });
  }

  const freeAiToggleBtn = document.getElementById("freeAiToggleBtn");
  const freeAiLamp = document.getElementById("freeAiLamp");
  const freeAiPanel = document.getElementById("freeAiPanel");
  const freeAiStatus = document.getElementById("freeAiStatus");
  let freeAiData = null;

  function freeAiRow(label, value) {
    const row = makeElement("div", "integration-workspace");
    const info = makeElement("div", "integration-workspace-info");
    info.appendChild(makeElement("strong", null, label));
    info.appendChild(makeElement("span", null, value));
    row.appendChild(info);
    return row;
  }

  function renderFreeAiStatus() {
    if (freeAiLamp) {
      const online = !!(freeAiData && freeAiData.status === "READY");
      freeAiLamp.classList.toggle("online", online);
      freeAiLamp.classList.toggle("offline", !online);
      freeAiLamp.setAttribute("aria-label", freeAiData ? "Status: " + freeAiData.status : "Tidak tersedia");
    }
  }

  function fetchFreeAiStatus() {
    return fetch(url("/api/free-ai/status"), { credentials: "same-origin" })
      .then(handleResponse)
      .then(function (data) {
        if (!data) return null;
        freeAiData = data;
        renderFreeAiStatus();
        return data;
      })
      .catch(function () {
        freeAiData = null;
        renderFreeAiStatus();
        return null;
      });
  }

  if (freeAiToggleBtn && freeAiPanel) {
    freeAiToggleBtn.addEventListener("click", function () {
      const open = freeAiPanel.hidden;
      freeAiPanel.hidden = !open;
      freeAiToggleBtn.setAttribute("aria-expanded", String(open));
      if (open) fetchFreeAiStatus();
    });
  }

  function orchestratorRow(label, value) {
    const row = document.createElement("div");
    row.className = "orchestrator-row";
    const left = document.createElement("span");
    left.textContent = label;
    const right = document.createElement("span");
    const text = value === undefined || value === null || value === "" ? "-" : String(value);
    right.textContent = text;
    row.appendChild(left);
    row.appendChild(right);
    return row;
  }

  function fillOrchestrator(node, rows, emptyText) {
    if (!node) return;
    node.replaceChildren();
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "orchestrator-empty";
      empty.textContent = emptyText;
      node.appendChild(empty);
      return;
    }
    rows.forEach(function (row) {
      node.appendChild(row);
    });
  }

  function orchestratorStage(task) {
    let checkpoint = {};
    try {
      checkpoint = JSON.parse(task.checkpoint || "{}") || {};
    } catch (error) {
      checkpoint = {};
    }
    const stage = checkpoint.stage || "";
    if (task.status === "WAITING_FOR_OWNER") return { step: 4, label: "Menunggu pemilik" };
    if (stage === "result") return { step: 4, label: "Menyusun hasil" };
    if (stage === "session-ready") return { step: 3, label: "Session siap" };
    if (stage === "pre-session") return { step: 3, label: "Menyiapkan session" };
    if (task.status === "PREPARING") return { step: 1, label: "Persiapan" };
    if (task.status === "QUEUED") return { step: 2, label: "Antrean kapasitas" };
    if (task.status === "SCHEDULED") return { step: 2, label: "Terjadwal" };
    if (task.status === "RUNNING") return { step: 3, label: "OpenCode berjalan" };
    return { step: 1, label: statusLabel(task.status) };
  }

  function renderOrchestrator(data) {
    if (!data) return;
    if (orchestratorUpdated) {
      orchestratorUpdated.textContent = "Diperbarui " + data.generated_at;
    }
    const health = data.health || {};
    const summary = data.summary || {};
    fillOrchestrator(
      orchestratorStatus,
      [
        orchestratorRow("Service", data.service),
        orchestratorRow("Emergency Stop", data.emergency_stop ? "AKTIF" : "inactive"),
        orchestratorRow("Owner", data.owner_user_id),
        orchestratorRow("Model", data.model),
        orchestratorRow("Worker", (health.active_workers || 0) + " / " + (health.max_workers || 0)),
        orchestratorRow("Session", (health.active_sessions || 0) + " / " + (health.max_sessions || 0)),
        orchestratorRow("Antrean", health.queued || 0),
        orchestratorRow("Kapasitas", health.capacity_available ? "tersedia" : "penuh"),
        orchestratorRow("Total tugas", "aktif " + ((summary.PREPARING || 0) + (summary.QUEUED || 0) + (summary.SCHEDULED || 0) + (summary.RUNNING || 0) + (summary.WAITING_FOR_OWNER || 0)) + " · selesai " + (summary.COMPLETED || 0) + " · gagal " + (summary.FAILED || 0)),
      ],
      "Status belum tersedia."
    );

    const active = (data.tasks || []).filter(function (task) {
      return ["QUEUED", "PREPARING", "SCHEDULED", "RUNNING", "WAITING_FOR_OWNER"].indexOf(task.status) !== -1;
    });
    if (!running) olypWorking(active.length > 0);
    fillOrchestrator(
      orchestratorTasks,
      active.map(function (task) {
        const stage = orchestratorStage(task);
        const identity = [
          task.workspace_code || task.workspace_id || "-",
          task.session_id || "-",
        ].join(" · ");
        const queueNote =
          task.status === "QUEUED" && task.evaluation
            ? " · " + String(task.evaluation).slice(0, 80)
            : "";
        return orchestratorRow(
          task.id,
          "Tahap " + stage.step + "/4 · " + stage.label + " · " + identity + queueNote
        );
      }),
      "Tidak ada tugas aktif."
    );

  }

  function fetchOrchestratorState() {
    if (!orchestratorStatus) return Promise.resolve(null);
    return fetch(url("/api/orchestrator/state"))
      .then(handleResponse)
      .then(function (data) {
        if (!data) return null;
        renderOrchestrator(data);
        return data;
      })
      .catch(function (error) {
        if (orchestratorUpdated) {
          orchestratorUpdated.textContent = (error && error.message) || "Gagal memuat status Orchestrator.";
        }
        return null;
      });
  }

  function syncOrchestratorPolling() {
    if (orchestratorTimer) {
      clearInterval(orchestratorTimer);
      orchestratorTimer = null;
    }
    if (body.dataset.page !== "orchestrator") return;
    fetchOrchestratorState();
    orchestratorTimer = setInterval(function () {
      if (body.dataset.page === "orchestrator") fetchOrchestratorState();
    }, 15000);
  }

  function syncWorkspaceStatePolling() {
    if (workspaceStateTimer) {
      clearInterval(workspaceStateTimer);
      workspaceStateTimer = null;
    }
    if (body.dataset.page !== "workspace" || !activeProject) return;
    workspaceStateTimer = setInterval(function () {
      if (body.dataset.page === "workspace" && activeProject) {
        loadWorkspaceState(activeProject);
      }
    }, 15000);
  }

  function renderTelegramWorkspaces() {
    if (!telegramWorkspaces) return;
    telegramWorkspaces.textContent = "";
    const workspaces =
      telegramStatus && Array.isArray(telegramStatus.workspaces)
        ? telegramStatus.workspaces
        : [];
    if (!workspaces.length) {
      telegramWorkspaces.appendChild(
        makeElement(
          "p",
          "integration-empty",
          "Belum ada Workspace. Buat proyek dari Workspace terlebih dahulu."
        )
      );
      return;
    }
    workspaces.forEach(function (workspace) {
      const row = makeElement("div", "integration-workspace");
      const info = makeElement("div", "integration-workspace-info");
      info.appendChild(makeElement("strong", null, displayWorkspaceCode(workspace.wp_code)));
      info.appendChild(makeElement("span", null, workspace.name || workspace.id));
      row.appendChild(info);

      telegramWorkspaces.appendChild(row);
    });
  }

  function displayProjectName(item) {
    let name = cleanDisplayText((item && (item.name || item.title)) || "");
    name = name.replace(/^Auto Orchestrator\s*/i, "").trim();
    if (!name) name = displayWorkspaceCode(item && item.wp_code ? item.wp_code : item && item.id);
    return name || "Proyek";
  }

  function statusLabel(status) {
    const labels = {
      COMPLETED: "Selesai",
      FAILED: "Gagal",
      CANCELLED: "Dibatalkan",
      RUNNING: "Berjalan",
      QUEUED: "Dalam antrean",
      SCHEDULED: "Dijadwalkan",
      PREPARING: "Menyiapkan",
      WAITING_FOR_OWNER: "Menunggu Pemilik",
    };
    return labels[String(status || "").toUpperCase()] || String(status || "Menunggu");
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  function highlightCode(text) {
    const value = String(text || "");
    const pattern = /(#.*$|\/\/.*$|\/\*[\s\S]*?\*\/|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`|\b(?:import|from|def|class|return|if|else|for|while|const|let|function|var|async|await|try|catch|new|true|false|null)\b)/gm;
    let output = "";
    let last = 0;
    let match = pattern.exec(value);
    while (match) {
      output += escapeHtml(value.slice(last, match.index));
      const token = match[0];
      if (/^(#|\/\/|\/\*)/.test(token)) {
        output += '<span class="code-comment">' + escapeHtml(token) + "</span>";
      } else if (/^["'`]/.test(token)) {
        output += '<span class="code-string">' + escapeHtml(token) + "</span>";
      } else {
        output += '<span class="code-keyword">' + escapeHtml(token) + "</span>";
      }
      last = match.index + token.length;
      match = pattern.exec(value);
    }
    output += escapeHtml(value.slice(last));
    return output;
  }

  function appendInfo(container, title, text, meta, className) {
    if (!container) return;
    const entry = makeElement("div", className || "workspace-entry");
    entry.appendChild(makeElement("strong", "workspace-entry-title", title));
    if (meta) entry.appendChild(makeElement("span", "workspace-entry-meta", meta));
    if (text) entry.appendChild(makeElement("p", "workspace-entry-text", text));
    container.appendChild(entry);
  }

  function finalResultText(value) {
    let text = cleanDisplayText(value);
    const marker = /(?:^|\n)\s*(?:FINAL|HASIL|JAWABAN|RESULT|RINGKASAN)\s*:\s*/gi;
    let match = marker.exec(text);
    let start = 0;
    while (match) {
      start = match.index + match[0].length;
      match = marker.exec(text);
    }
    if (start) text = text.slice(start);
    text = text.replace(/```[\s\S]*?```/g, "");
    text = text
      .split("\n")
      .map(function (line) {
        return line.replace(/\s+$/, "");
      })
      .filter(function (line) {
        const trimmed = line.trim();
        if (!trimmed) return false;
        return !/^(?:>|\$|npm |npx |pip |git |python3? |node |cd |sudo |opencode |tool|call|thinking|running|exec)/i.test(
          trimmed
        );
      })
      .join("\n")
      .trim();
    return text || "Selesai tanpa ringkasan tekstual.";
  }

  function validationText(raw) {
    try {
      const value = JSON.parse(raw || "{}");
      if (!value.status) return "";
      return value.status + (value.detail ? " • " + value.detail : "");
    } catch (error) {
      return "";
    }
  }

  function renderMediaViewer(artifacts, selected) {
    if (!workspaceMedia) return;
    workspaceMedia.textContent = "";
    if (!artifacts.length) {
      workspaceMedia.appendChild(makeElement("div", "workspace-media-frame"));
      return;
    }
    const index = Math.max(0, Math.min(selected || 0, artifacts.length - 1));
    const artifact = artifacts[index];
    const tabs = makeElement("div", "workspace-media-tabs");
    artifacts.forEach(function (entry, position) {
      const tab = makeElement(
        "button",
        "workspace-media-tab" + (position === index ? " is-active" : ""),
        entry.name || entry.path || "File " + (position + 1)
      );
      tab.type = "button";
      tab.addEventListener("click", function () {
        renderMediaViewer(artifacts, position);
      });
      tabs.appendChild(tab);
    });
    workspaceMedia.appendChild(tabs);

    const frame = makeElement("div", "workspace-media-frame");
    if (artifact.category === "image") {
      const image = document.createElement("img");
      image.src = url(artifact.preview_url);
      image.alt = artifact.name || "Preview artefak";
      frame.appendChild(image);
    } else if (artifact.category === "pdf" || artifact.category === "html") {
      const viewer = document.createElement("iframe");
      viewer.src = url(artifact.preview_url);
      viewer.loading = "lazy";
      viewer.title = artifact.name || "Preview artefak";
      if (artifact.category === "html") viewer.setAttribute("sandbox", "");
      frame.appendChild(viewer);
    } else {
      fetch(url(artifact.preview_url))
        .then(function (response) {
          return response.ok ? response.text() : "";
        })
        .then(function (text) {
          const code = document.createElement("pre");
          code.innerHTML = highlightCode(text);
          frame.appendChild(code);
        })
        .catch(function () {});
    }
    workspaceMedia.appendChild(frame);

    const actions = makeElement("div", "workspace-media-actions");
    const open = document.createElement("a");
    open.href = url(artifact.preview_url);
    open.target = "_blank";
    open.rel = "noopener noreferrer";
    open.textContent = "Buka";
    actions.appendChild(open);
    const download = document.createElement("a");
    download.href = url(artifact.download_url);
    download.download = artifact.name || "";
    download.rel = "noopener noreferrer";
    download.textContent = "Unduh";
    actions.appendChild(download);
    workspaceMedia.appendChild(actions);
  }

  function renderArtifacts(artifacts) {
    renderMediaViewer(artifacts, 0);
  }

  function isPlaceholderIndex(artifact) {
    const name = String((artifact && (artifact.name || artifact.path)) || "")
      .split("/")
      .pop();
    const size = Number(artifact && artifact.size);
    return /^index\.html?$/i.test(name) && size < 512;
  }

  function loadWorkspaceArtifacts(item) {
    if (!item || !item.id) return Promise.resolve(null);
    return fetch(url("/api/workspace/artifacts?id=" + encodeURIComponent(item.id)))
      .then(handleResponse)
      .then(function (data) {
        const artifacts = data && Array.isArray(data.artifacts) ? data.artifacts : [];
        const visible = artifacts.filter(function (artifact) {
          return !isPlaceholderIndex(artifact);
        });
        renderArtifacts(visible);
        return data;
      })
      .catch(function () {
        renderArtifactFallback();
      });
  }

  function renderArtifactFallback() {
    renderMediaViewer([], 0);
  }

  function renderWorkspaceState(tasks) {
    if (!workspaceResult) return;
    workspaceResult.textContent = "";
    const finished = (tasks || []).filter(function (task) {
      return task && (task.status === "COMPLETED" || task.status === "FAILED");
    });
    if (!finished.length) return;
    finished.forEach(function (task, index) {
      const artifacts = Array.isArray(task.artifacts)
        ? task.artifacts
            .map(function (entry) {
              return entry && (entry.name || entry.path);
            })
            .filter(Boolean)
            .join(", ")
        : "";
      appendInfo(
        workspaceResult,
        "Hasil Tugas " + (index + 1),
        finalResultText(task.evaluation || task.last_output),
        [statusLabel(task.status), task.finished_at || "-", artifacts ? "Artefak: " + artifacts : ""]
          .filter(Boolean)
          .join(" • "),
        "workspace-result-entry"
      );
    });
  }

  function loadWorkspaceState(item) {
    if (!item || !item.id) return Promise.resolve(null);
    return fetch(url("/api/orchestrator/state"))
      .then(handleResponse)
      .then(function (state) {
        if (!state) return null;
        updateEscalationNotice(state.tasks);
        const tasks = Array.isArray(state.tasks)
          ? state.tasks.filter(function (task) {
              return task && task.workspace_id === item.id;
            })
          : [];
        if (!running) {
          olypWorking(tasks.some(function (task) {
            return ["PREPARING", "SCHEDULED", "RUNNING", "WAITING_FOR_OWNER"].indexOf(task && task.status) !== -1;
          }));
        }
        if (!tasks.length && item && Array.isArray(item.history) && item.history.length) {
          renderWorkspaceState(
            item.history.map(function (entry) {
              return {
                status: "COMPLETED",
                evaluation: entry && entry.output ? entry.output : "",
                finished_at: entry && entry.at ? entry.at : "",
              };
            })
          );
          return state;
        }
        renderWorkspaceState(tasks);
        return state;
      })
      .catch(function () {});
  }

  function cleanDisplayText(value) {
    return String(value == null ? "" : value)
      .replace(/ORCH-[0-9A-Za-z-]+/g, "")
      .replace(/\b(?:WP|PROJECT|SESSION)-\d+\b/gi, "")
      .replace(/\bses_[0-9A-Za-z]+\b/g, "")
      .replace(/\/home\/ubuntu\/OLYPHANTS\/users\/user_\d+\/projects\/[^\s]+/g, "")
      .replace(/[ \t]{2,}/g, " ")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function setWorkspaceStatus(text) {
    if (!workspaceStatus) return;
    const value = cleanDisplayText(text);
    workspaceStatus.hidden = false;
    workspaceStatus.textContent = "Status: " + value;
    olypWorking(/^(Memproses|Berjalan|Menjalankan)$/i.test(value));
  }

  function setWorkspaceComposer(open) {
    if (!workspaceComposer || !workspaceComposeToggle) return;
    workspaceComposer.hidden = !open;
    workspaceComposeToggle.setAttribute("aria-expanded", String(open));
    workspaceComposeToggle.classList.remove("is-bursting", "is-returning");
    void workspaceComposeToggle.offsetWidth;
    if (open) {
      if (workspaceComposeFab) workspaceComposeFab.classList.remove("is-panel-open", "is-returning");
      workspaceComposeToggle.classList.add("is-bursting");
      window.setTimeout(function () {
        if (!workspaceComposer.hidden && workspaceComposeFab) {
          workspaceComposeFab.classList.add("is-panel-open");
        }
        workspaceComposeToggle.classList.remove("is-bursting");
      }, 520);
    } else {
      if (workspaceComposeFab) workspaceComposeFab.classList.remove("is-panel-open");
      workspaceComposeToggle.classList.add("is-returning");
      window.setTimeout(function () {
        workspaceComposeToggle.classList.remove("is-returning");
      }, 420);
    }
    if (open && workspacePrompt) workspacePrompt.focus();
  }

  function escalationDetail(task) {
    let detail = task && task.escalation;
    if (typeof detail === "string") {
      try {
        detail = JSON.parse(detail);
      } catch (error) {
        detail = {};
      }
    }
    return detail && typeof detail === "object" ? detail : {};
  }

  function escalationSummary(task) {
    const detail = escalationDetail(task);
    const parts = [detail.kendala, detail.kebutuhan, detail.tindakan]
      .map(function (value) {
        return cleanDisplayText(value);
      })
      .filter(Boolean);
    return (
      parts.join(" • ") ||
      cleanDisplayText(task && (task.evaluation || task.name)) ||
      "Menunggu keputusan pemilik."
    );
  }

  function escalationSteps(task) {
    const detail = escalationDetail(task);
    const lines = [
      task ? "Task: " + (task.id || "-") : "",
      detail.kendala ? "Kendala: " + cleanDisplayText(detail.kendala) : "",
      detail.kebutuhan ? "Kebutuhan: " + cleanDisplayText(detail.kebutuhan) : "",
      detail.progres ? "Progres: " + cleanDisplayText(detail.progres) : "",
      detail.tindakan ? "Tindakan: " + cleanDisplayText(detail.tindakan) : "",
      task && task.evaluation ? "Catatan: " + cleanDisplayText(task.evaluation) : "",
    ]
      .filter(Boolean)
      .join("\n");
    return escalationSummary(task) + "\n\n" + lines;
  }

  function updateEscalationNotice(tasks) {
    const all = Array.isArray(tasks) ? tasks : [];
    const alerts = all.filter(function (task) {
      return task && (task.status === "WAITING_FOR_OWNER" || task.escalation);
    });
    const relevant =
      alerts.find(function (task) {
        return activeProject && task.workspace_id === activeProject.id;
      }) || alerts[0] || null;
    activeEscalation = relevant;
    escalationStepsVisible = false;
    if (composeAlert) {
      composeAlert.hidden = alerts.length === 0;
      composeAlert.textContent = String(alerts.length);
    }
    if (composerNotice) composerNotice.hidden = !relevant;
    if (composerNoticeText) {
      composerNoticeText.textContent = relevant ? escalationSummary(relevant) : "";
    }
    if (composerStepBtn) composerStepBtn.textContent = "Lihat langkah";
    olypEscalation(relevant);
  }

  function toggleEscalationSteps() {
    if (!activeEscalation || !composerNoticeText || !composerStepBtn) return;
    escalationStepsVisible = !escalationStepsVisible;
    composerNoticeText.textContent = escalationStepsVisible
      ? escalationSteps(activeEscalation)
      : escalationSummary(activeEscalation);
    composerStepBtn.textContent = escalationStepsVisible ? "Ringkas" : "Lihat langkah";
  }

  function dashboardCommand(prompt) {
    const match = /^(TERUSKAN|LANJUTKAN|LANGKAH)\s+(ORCH-[0-9A-Za-z-]+)/i.exec(
      String(prompt || "").trim()
    );
    if (!match) return null;
    const command = match[1].toUpperCase();
    const taskId = match[2];
    if (command === "LANGKAH") {
      return fetch(url("/api/orchestrator/state"))
        .then(handleResponse)
        .then(function (state) {
          const tasks = state && Array.isArray(state.tasks) ? state.tasks : [];
          const task = tasks.find(function (entry) {
            return entry && entry.id === taskId;
          });
          if (!task) throw new Error("Task tidak ditemukan.");
          activeEscalation = task;
          escalationStepsVisible = true;
          if (composerNotice) composerNotice.hidden = false;
          if (composerNoticeText) composerNoticeText.textContent = escalationSteps(task);
          if (composerStepBtn) composerStepBtn.textContent = "Ringkas";
          appendInfo(
            workspaceResult,
            "Langkah Selanjutnya",
            escalationSteps(task),
            "Eskalasi",
            "workspace-result-entry"
          );
          setWorkspaceComposer(true);
          olypEscalation(task, true);
        });
    }
    return postJsonDetailed("/api/orchestrator/action", {
      action: "resume",
      task_id: taskId,
    }).then(function (result) {
      if (result.status !== 200 || !result.data || !result.data.ok) {
        throw new Error((result.data && result.data.message) || "Perintah gagal.");
      }
      appendInfo(
        workspaceResult,
        "Langkah Selanjutnya",
        result.data.message || "Perintah diterima.",
        "Selesai",
        "workspace-result-entry"
      );
      updateEscalationNotice([]);
      if (activeProject) loadWorkspaceState(activeProject);
    });
  }

  function showProjects() {
    if (activeProject) {
      postJsonDetailed("/api/workspace/close", {}).catch(function () {});
    }
    setPage("olyphants-code");
    body.dataset.view = "projects";
    activeProject = null;
    if (projectsView) projectsView.hidden = false;
    if (workspaceStatus)     workspaceStatus.hidden = true;
    setWorkspaceComposer(false);
    updateEscalationNotice([]);
    syncWorkspaceStatePolling();
    loadProjects();
  }

  function showWorkspace(item) {
    if (!item || !item.id) return Promise.resolve(null);
    const previous = activeProject && activeProject.id !== item.id ? activeProject : null;
    const opening = previous
      ? postJsonDetailed("/api/workspace/close", {}).catch(function () {})
      : Promise.resolve(null);
    return opening
      .then(function () {
        return postJsonDetailed("/api/workspace/open", { id: item.id });
      })
      .then(function (result) {
        if (result.status === 404) {
          window.alert("Proyek tidak ditemukan.");
          return null;
        }
        if (result.status !== 200) return null;
        setPage("workspace");
        body.dataset.view = "workspace";
        activeProject = Object.assign({}, item, result.data.active || {});
        if (workspaceName) {
          workspaceName.textContent = displayProjectName(activeProject);
        }
        if (workspaceStatus) workspaceStatus.hidden = true;
        setWorkspaceComposer(false);
        if (workspacePrompt) {
          workspacePrompt.value = "";
          workspacePrompt.focus();
        }
        if (Array.isArray(activeProject.artifacts) && activeProject.artifacts.length) {
          renderArtifacts(activeProject.artifacts);
        }
        return Promise.all([
          loadWorkspaceArtifacts(item),
          loadWorkspaceState(item),
        ]).then(function () {
          syncWorkspaceStatePolling();
          return activeProject;
        });
      });
  }

  hamburgerBtn.addEventListener("click", function () {
    if (menuBackdrop.hasAttribute("open")) cancelMenu();
    else openMenu();
  });

  menuBackdrop.addEventListener("click", function (event) {
    if (event.target === menuBackdrop) cancelMenu();
  });

  menuPanel.addEventListener("click", function (event) {
    const item = event.target.closest(".menu-item");
    if (!item) return;
    if (item.dataset.action === "logout") {
      csrfPost("/api/logout").then(function () {
        location.replace("/login");
      });
      return;
    }
    if (item.dataset.goto === "olyphants-code") {
      showProjects();
    } else {
      setPage(item.dataset.goto);
      if (item.dataset.goto === "integrasi") {
        fetchTelegramStatus();
        fetchDanaStatus();
        fetchFreeAiStatus();
      }
    }
    closeMenu();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") cancelMenu();
  });

  document.querySelectorAll("[data-open-page]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (button.dataset.openPage === "olyphants-code") showProjects();
      else {
        setPage(button.dataset.openPage);
        if (button.dataset.openPage === "integrasi") {
          fetchTelegramStatus();
          fetchDanaStatus();
          fetchFreeAiStatus();
        }
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  function makeElement(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function modelLabel(id) {
    return MODEL_LABELS[id] || id.replace("opencode/", "");
  }

  function renderModelOptions() {
    if (!modelOptions) return;
    modelOptions.textContent = "";
    AI_MODELS.forEach(function (id) {
      const option = makeElement("button", "model-option");
      option.type = "button";
      option.title = modelLabel(id);
      option.appendChild(makeElement("span", null, modelLabel(id)));
      if (id === selectedModel) {
        option.classList.add("active");
        option.appendChild(makeElement("span", "model-check", "\u2713"));
      }
      option.addEventListener("click", function () {
        selectedModel = id;
        try {
          localStorage.setItem("olyphants.model", id);
        } catch (error) {}
        renderModelOptions();
        closeModelPopover();
      });
      modelOptions.appendChild(option);
    });
    modelTriggers.forEach(function (trigger) {
      trigger.title = "Model: " + modelLabel(selectedModel);
    });
  }

  function openModelPopover() {
    if (!modelPopover) return;
    renderModelOptions();
    modelPopover.hidden = false;
    modelTriggers.forEach(function (trigger) {
      trigger.setAttribute("aria-expanded", "true");
    });
  }

  function closeModelPopover() {
    if (!modelPopover) return;
    modelPopover.hidden = true;
    modelTriggers.forEach(function (trigger) {
      trigger.setAttribute("aria-expanded", "false");
    });
  }

  function renderProjects(data) {
    if (!projectGrid) return;
    const items = Array.isArray(data && data.items)
      ? data.items.filter(function (item) {
          return item && typeof item === "object" && item.id;
        })
      : [];
    projectGrid.textContent = "";
    if (!items.length) {
      projectGrid.appendChild(
        makeElement("p", "project-empty", "Belum ada proyek. Tambahkan proyek untuk memulai.")
      );
      return;
    }
    items.forEach(function (item) {
      const card = makeElement("article", "project-card");
      const main = makeElement("div", "project-card-main");
      const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      icon.setAttribute("viewBox", "0 0 24 24");
      icon.setAttribute("fill", "none");
      icon.setAttribute("stroke", "currentColor");
      icon.setAttribute("stroke-width", "1.7");
      icon.setAttribute("stroke-linecap", "round");
      icon.setAttribute("stroke-linejoin", "round");
      icon.setAttribute("class", "project-folder-icon");
      icon.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute(
        "d",
        "M3 7.5A1.5 1.5 0 0 1 4.5 6h4.2l1.8 2h9A1.5 1.5 0 0 1 21 9.5v8A1.5 1.5 0 0 1 19.5 19h-15A1.5 1.5 0 0 1 3 17.5v-10Z"
      );
      icon.appendChild(path);
      main.appendChild(icon);
      main.appendChild(makeElement("span", "project-card-name", displayProjectName(item)));
      const actions = makeElement("div", "project-card-actions");
      const enter = makeElement("button", "project-enter", "Masuk");
      enter.type = "button";
      function openProject() {
        enter.disabled = true;
        fetch(url("/api/workspace/project?id=" + encodeURIComponent(item.id)))
          .then(handleResponse)
          .then(function (result) {
            if (result) return showWorkspace(result);
            return null;
          })
          .catch(function () {})
          .finally(function () {
            enter.disabled = false;
          });
      }
      enter.addEventListener("click", openProject);
      const trash = makeElement("button", "project-delete");
      trash.type = "button";
      trash.setAttribute("aria-label", "Hapus proyek " + displayProjectName(item));
      trash.setAttribute("title", "Hapus proyek beserta folder dan artefak");
      const trashIcon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      trashIcon.setAttribute("viewBox", "0 0 24 24");
      trashIcon.setAttribute("fill", "none");
      trashIcon.setAttribute("stroke", "currentColor");
      trashIcon.setAttribute("stroke-width", "1.7");
      trashIcon.setAttribute("stroke-linecap", "round");
      trashIcon.setAttribute("stroke-linejoin", "round");
      trashIcon.setAttribute("aria-hidden", "true");
      [
        "M4 7h16",
        "M9 7V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V7",
        "M6 7l1 12a1.5 1.5 0 0 0 1.5 1.4h7A1.5 1.5 0 0 0 17 19l1-12",
        "M10 11v6",
        "M14 11v6",
      ].forEach(function (value) {
        const segment = document.createElementNS("http://www.w3.org/2000/svg", "path");
        segment.setAttribute("d", value);
        trashIcon.appendChild(segment);
      });
      trash.appendChild(trashIcon);
      trash.addEventListener("click", function () {
        const label = displayProjectName(item);
        if (!window.confirm("HAPUS PERMANEN proyek '" + label + "'? Folder dan artefak ikut dihapus. Tindakan ini tidak dapat dibatalkan.")) {
          return;
        }
        trash.disabled = true;
        postJsonDetailed("/api/workspace/delete-folder", {
          id: item.id,
          confirm: true,
        })
          .then(function (result) {
            if (result.status === 401) return null;
            if (result.status !== 200 || !result.data || !result.data.ok) {
              throw new Error(
                (result.data && (result.data.error || result.data.message)) ||
                  "Permintaan gagal."
              );
            }
            return loadProjects();
          })
          .catch(function (error) {
            window.alert(
              "Gagal menghapus proyek '" +
                label +
                "': " +
                (error.message || "kesalahan tidak diketahui") +
                " Data tidak berubah."
            );
          })
          .finally(function () {
            trash.disabled = false;
          });
      });
      actions.appendChild(enter);
      actions.appendChild(trash);
      main.addEventListener("click", openProject);
      card.appendChild(main);
      card.appendChild(actions);
      projectGrid.appendChild(card);
    });
  }

  function loadProjects() {
    if (!projectGrid) return Promise.resolve(null);
    return fetch(url("/api/projects"))
      .then(handleResponse)
      .then(function (data) {
        if (data) renderProjects(data);
        return data;
      })
      .catch(function () {
        projectGrid.textContent = "";
        return null;
      });
  }

  function openProjectCreateModal() {
    if (!projectCreateModal) return;
    projectCreateModal.hidden = false;
    if (projectCreateInput) {
      projectCreateInput.value = "";
      projectCreateInput.focus();
    }
  }

  function closeProjectCreateModal() {
    if (projectCreateModal) projectCreateModal.hidden = true;
  }

  function submitProjectCreate() {
    const raw = projectCreateInput ? projectCreateInput.value.trim() : "";
    if (!raw) {
      if (projectCreateInput) projectCreateInput.focus();
      return;
    }
    const storageKey = "olyphants.workspace.createRequestId";
    let requestId = null;
    try {
      requestId = sessionStorage.getItem(storageKey);
    } catch (error) {}
    if (!requestId) {
      requestId =
        Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
      try {
        sessionStorage.setItem(storageKey, requestId);
      } catch (error) {}
    }
    if (workspaceCreateBtn) workspaceCreateBtn.disabled = true;
    if (projectCreateConfirm) projectCreateConfirm.disabled = true;
    csrfPost("/api/workspace/create", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: raw, request_id: requestId }),
    })
      .then(handleResponse)
      .then(function (result) {
        if (!result || !result.item) {
          throw new Error("Proyek baru tidak dikembalikan server.");
        }
        try {
          sessionStorage.removeItem(storageKey);
        } catch (error) {}
        closeProjectCreateModal();
        return Promise.all([loadProjects(), showWorkspace(result.item)]);
      })
      .catch(function (error) {
        try {
          sessionStorage.removeItem(storageKey);
        } catch (storageError) {}
        window.alert(error.message);
      })
      .finally(function () {
        if (workspaceCreateBtn) workspaceCreateBtn.disabled = false;
        if (projectCreateConfirm) projectCreateConfirm.disabled = false;
      });
  }

  if (workspaceCreateBtn) {
    workspaceCreateBtn.addEventListener("click", openProjectCreateModal);
  }
  if (projectCreateCancel) {
    projectCreateCancel.addEventListener("click", closeProjectCreateModal);
  }
  if (projectCreateConfirm) {
    projectCreateConfirm.addEventListener("click", submitProjectCreate);
  }
  if (projectCreateInput) {
    projectCreateInput.addEventListener("keydown", function (event) {
      if (event.key === "Enter") submitProjectCreate();
    });
  }
  if (projectCreateModal) {
    projectCreateModal.addEventListener("click", function (event) {
      if (event.target === projectCreateModal) closeProjectCreateModal();
    });
  }
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeProjectCreateModal();
      setWorkspaceComposer(false);
    }
  });
  if (workspaceComposeToggle) {
    workspaceComposeToggle.addEventListener("click", function (event) {
      event.stopPropagation();
      setWorkspaceComposer(workspaceComposer.hidden);
    });
  }
  if (workspaceComposerClose) {
    workspaceComposerClose.addEventListener("click", function (event) {
      event.stopPropagation();
      setWorkspaceComposer(false);
    });
  }
  if (composerStepBtn) composerStepBtn.addEventListener("click", toggleEscalationSteps);
  if (workspaceComposeFab) {
    document.addEventListener("click", function (event) {
      if (!workspaceComposer.hidden && !workspaceComposeFab.contains(event.target)) {
        setWorkspaceComposer(false);
      }
    });
  }

  if (workspaceRunBtn) {
    workspaceRunBtn.addEventListener("click", function () {
      if (!activeProject || running || !workspacePrompt) return;
      const prompt = workspacePrompt.value.trim();
      if (!prompt) return;
      const command = dashboardCommand(prompt);
      if (command) {
        running = true;
        workspaceRunBtn.disabled = true;
        setWorkspaceStatus("Memproses");
        command
          .then(function (result) {
            if (workspacePrompt) workspacePrompt.value = "";
            const message =
              (result && result.data && result.data.message) || "Perintah diterima.";
            olypStatus(message);
            setWorkspaceStatus("Selesai");
          })
          .catch(function (error) {
            appendInfo(
              workspaceResult,
              "Perintah Gagal",
              finalResultText(error.message),
              "Gagal",
              "workspace-result-entry"
            );
            olypStatus(finalResultText(error.message), true);
            setWorkspaceStatus("Gagal");
          })
          .finally(function () {
            running = false;
            workspaceRunBtn.disabled = false;
            setWorkspaceComposer(false);
          });
        return;
      }
      running = true;
      workspaceRunBtn.disabled = true;
      setWorkspaceStatus("Memproses");
      csrfPost("/api/olyphants-code/run", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            prompt: prompt,
            model: selectedModel,
            project_id: activeProject.id,
          }),
      })
        .then(handleResponse)
        .then(function (result) {
          if (!result) return;
          const output = finalResultText(result.output || "(tanpa output)");
          appendInfo(workspaceResult, "Hasil Tugas", output, "Selesai", "workspace-result-entry");
          if (Array.isArray(result.artifacts)) renderArtifacts(result.artifacts);
          if (workspacePrompt) workspacePrompt.value = "";
          olypStatus(output.slice(0, 220));
          setWorkspaceStatus("Selesai");
        })
        .catch(function (error) {
          appendInfo(workspaceResult, "Hasil Tugas", finalResultText(error.message), "Gagal", "workspace-result-entry");
          olypStatus(finalResultText(error.message), true);
          setWorkspaceStatus("Gagal");
        })
        .finally(function () {
          running = false;
          workspaceRunBtn.disabled = false;
          setWorkspaceComposer(false);
        });
    });
  }

  document.addEventListener("olyp:send", function (event) {
    const detail = event.detail || {};
    const text = String(detail.text || "").trim();
    const target = String(detail.project_id || "");
    if (!text) return olypStatus("Tulis sesuatu dulu", true);
    if (!workspacePrompt || !workspaceRunBtn) {
      return olypStatus("sementara tidak aktif", true);
    }
    if (running) {
      olypWorking(true);
      return olypStatus("Masih memproses", true);
    }
    openOlypTarget(target || (activeProject && activeProject.id))
      .then(function (ok) {
        if (!ok) throw new Error("Pilih workspace dulu.");
        workspacePrompt.value = text;
        olypStatus("Diteruskan ke " + displayWorkspaceCode(activeProject.wp_code));
        workspaceRunBtn.click();
      })
      .catch(function (error) {
        olypStatus(error.message || "Gagal membuka workspace.", true);
      });
  });

  document.addEventListener("olyp:focus", function (event) {
    const projectId = String((event.detail && event.detail.project_id) || "");
    openOlypTarget(projectId).catch(function (error) {
      olypStatus(error.message || "Gagal membuka workspace.", true);
    });
  });

  if (telegramToggleBtn && telegramPanel) {
    telegramToggleBtn.addEventListener("click", function () {
      const open = telegramPanel.hidden;
      telegramPanel.hidden = !open;
      telegramToggleBtn.setAttribute("aria-expanded", String(open));
      if (open) fetchTelegramStatus();
    });
  }

  if (danaConnectBtn) {
    danaConnectBtn.addEventListener("click", connectDana);
  }

  if (tiktokToggleBtn && tiktokPanel) {
    tiktokToggleBtn.addEventListener("click", function () {
      const open = tiktokPanel.hidden;
      tiktokPanel.hidden = !open;
      tiktokToggleBtn.setAttribute("aria-expanded", String(open));
      if (open) fetchTiktokStatus();
    });
  }

  if (tiktokConnectBtn) {
    tiktokConnectBtn.addEventListener("click", function () {
      location.assign("/api/tiktok/login");
    });
  }

  if (tiktokDraftBtn) {
    tiktokDraftBtn.addEventListener("click", function () { tiktokPost("draft"); });
  }

  if (tiktokDirectBtn) {
    tiktokDirectBtn.addEventListener("click", function () { tiktokPost("direct"); });
  }

  modelTriggers.forEach(function (trigger) {
    trigger.addEventListener("click", function (event) {
      event.stopPropagation();
      if (modelPopover && !modelPopover.hidden) closeModelPopover();
      else openModelPopover();
    });
  });

  const modelPopoverClose = document.getElementById("modelPopoverClose");
  if (modelPopoverClose) {
    modelPopoverClose.addEventListener("click", closeModelPopover);
  }

  document.addEventListener("click", function (event) {
    if (!modelPopover || modelPopover.hidden) return;
    if (modelPopover.contains(event.target)) return;
    if (event.target.closest("[data-model-trigger]")) return;
    closeModelPopover();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeModelPopover();
  });

  const wpMenuBtn = document.getElementById("wpMenuBtn");
  const wpPanel = document.getElementById("wpPanel");
  const wpList = document.getElementById("wpList");
  const wpCreateModal = document.getElementById("wpCreateModal");
  const wpCreateInput = document.getElementById("wpCreateInput");
  const wpCreateCancel = document.getElementById("wpCreateCancel");
  const wpCreateConfirm = document.getElementById("wpCreateConfirm");

  function wpRow(label, sub, onPick, onDelete, nameClass) {
    const row = document.createElement("div");
    row.className = "integration-workspace";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "wp-open";
    const info = makeElement("div", "integration-workspace-info");
    if (label) {
      info.appendChild(makeElement("strong", null, label));
      if (sub) info.appendChild(makeElement("span", nameClass || "oly-brand", sub));
    } else if (sub) {
      info.appendChild(makeElement("strong", nameClass, sub));
    }
    open.appendChild(info);
    open.addEventListener("click", onPick);
    row.appendChild(open);
    if (onDelete) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "wp-delete";
      remove.title = "Hapus WP beserta seluruh data";
      remove.setAttribute("aria-label", "Hapus " + label);
      remove.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16"></path><path d="M9 7V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V7"></path><path d="M6 7l1 12a1.5 1.5 0 0 0 1.5 1.4h7A1.5 1.5 0 0 0 17 19l1-12"></path><path d="M10 11v6"></path><path d="M14 11v6"></path></svg>';
      remove.addEventListener("click", function () {
        onDelete(remove);
      });
      row.appendChild(remove);
    }
    return row;
  }

  function deleteWp(item, button) {
    const label = String(item.name || item.id || "WP");
    const confirmation = window.confirm(
      "HAPUS PERMANEN WP \"" + label + "\"?\n\n" +
      "Seluruh file proyek, source code, hasil pekerjaan, session, riwayat, dan data WP ini akan dihapus.\n" +
      "Tindakan ini tidak dapat dibatalkan."
    );
    if (!confirmation) return;
    const originalIcon = button ? button.innerHTML : "";
    if (button) {
      button.disabled = true;
      button.innerHTML = '<span class="wp-spinner" aria-hidden="true"></span>';
    }
    postJsonDetailed("/api/wp/delete", { id: item.id, confirm: true })
      .then(function (result) {
        if (result.status !== 200 || !result.data || !result.data.ok) {
          throw new Error(
            (result.data && (result.data.error || result.data.detail)) || "Penghapusan gagal."
          );
        }
        return loadWpList();
      })
      .catch(function (error) {
        window.alert("Gagal menghapus WP: " + error.message);
      })
      .finally(function () {
        if (button && document.contains(button)) {
          button.disabled = false;
          button.innerHTML = originalIcon;
        }
      });
  }

  function renderWpList(items) {
    if (!wpList) return;
    wpList.textContent = "";
    (items || []).forEach(function (item, index) {
      wpList.appendChild(
        wpRow(
          item.locked ? "" : "WP-" + String(index + 1).padStart(3, "0"),
          String(item.name || item.id || ""),
          function () {
            location.assign(item.locked
              ? "/wp/" + encodeURIComponent(String(item.id)) + "/app"
              : "/wp/" + encodeURIComponent(String(item.id)) + "/hasil");
          },
          item.locked ? null : function (remove) {
            deleteWp(item, remove);
          },
          item.locked ? "oc-text" : null
        )
      );
    });
  }

  function loadWpList() {
    if (!wpList) return Promise.resolve([]);
    return fetch(url("/api/wp/list"), { credentials: "same-origin" })
      .then(handleResponse)
      .then(function (data) {
        const items = data && Array.isArray(data.items) ? data.items : [];
        renderWpList(items);
        return items;
      })
      .catch(function () {
        renderWpList([]);
        return [];
      });
  }

  const termOlyMenuBtn = document.getElementById("termOlyMenuBtn");
  const termFrontFrame = document.getElementById("termFrontFrame");
  const termFrontWpBtn = document.getElementById("termFrontWpBtn");
  const termFrontPanel = document.getElementById("termFrontPanel");
  const termFrontList = document.getElementById("termFrontList");
  let termFrontLoaded = false;
  let termFrontCurrentId = "";

  function openTermFront(wpId, label) {
    if (!termFrontFrame || !wpId) return;
    termFrontCurrentId = wpId;
    const badge = document.getElementById("termFrontBadge");
    if (badge) {
      badge.textContent = label ? (String(wpId).toUpperCase() + " · " + label) : String(wpId).toUpperCase();
      badge.hidden = false;
    }
    termFrontFrame.src = "/wp/" + encodeURIComponent(wpId) + "/terminal";
  }

  function renderTermFrontList(items) {
    if (!termFrontList) return;
    termFrontList.textContent = "";
    termFrontList.appendChild(wpRow("+ New WP", "", openWpCreateModal));
    (items || []).forEach(function (it, index) {
      termFrontList.appendChild(
        wpRow(
          it.locked ? "" : "WP-" + String(index + 1).padStart(3, "0"),
          String(it.name || it.id || ""),
          function () {
            openTermFront(it.id, String(it.name || it.id || ""));
            if (termFrontPanel) termFrontPanel.hidden = true;
            if (termFrontWpBtn) termFrontWpBtn.setAttribute("aria-expanded", "false");
          },
          it.locked ? null : function (remove) { deleteWp(it, remove); },
          it.locked ? "oc-text" : null
        )
      );
    });
  }

  function loadTermFront() {
    return fetch(url("/api/wp/list"), { credentials: "same-origin" })
      .then(handleResponse)
      .then(function (data) {
        const items = (data && Array.isArray(data.items) ? data.items : []);
        renderTermFrontList(items);
        if (items.length && !termFrontCurrentId) {
          openTermFront(items[items.length - 1].id, String(items[items.length - 1].name || items[items.length - 1].id || ""));
        }
        return items;
      })
      .catch(function () { return []; });
  }

  // Kunci tinggi halaman terminal ke viewport visual: saat keyboard HP tampil,
  // halaman menyusut mengikuti area terlihat — tidak terdorong/scroll ke atas.
  function syncTermViewport() {
    const vv = window.visualViewport;
    const h = vv ? Math.round(vv.height) : window.innerHeight;
    if (h > 0) document.documentElement.style.setProperty("--term-vh", h + "px");
  }
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", syncTermViewport);
    window.visualViewport.addEventListener("scroll", syncTermViewport);
  }
  window.addEventListener("resize", syncTermViewport);
  syncTermViewport();

  if (termOlyMenuBtn) {
    termOlyMenuBtn.addEventListener("click", function () {
      setPage("terminal");
      if (!termFrontLoaded) {
        termFrontLoaded = true;
        loadTermFront();
      }
    });
  }

  if (termFrontWpBtn && termFrontPanel) {
    termFrontWpBtn.addEventListener("click", function () {
      const open = termFrontPanel.hidden;
      termFrontPanel.hidden = !open;
      termFrontWpBtn.setAttribute("aria-expanded", String(open));
      if (open) loadTermFront();
    });
  }

  if (wpMenuBtn && wpPanel) {
    wpMenuBtn.addEventListener("click", function () {
      const open = wpPanel.hidden;
      wpPanel.hidden = !open;
      wpMenuBtn.setAttribute("aria-expanded", String(open));
      if (open) loadWpList();
    });
  }

  function openWpCreateModal() {
    if (!wpCreateModal) return;
    wpCreateModal.hidden = false;
    if (wpCreateInput) {
      wpCreateInput.value = "";
      wpCreateInput.focus();
    }
  }

  function closeWpCreateModal() {
    if (wpCreateModal) wpCreateModal.hidden = true;
  }

  function submitWpCreate() {
    const raw = wpCreateInput ? wpCreateInput.value.trim() : "";
    if (!raw) {
      if (wpCreateInput) wpCreateInput.focus();
      return;
    }
    if (wpCreateConfirm) wpCreateConfirm.disabled = true;
    csrfPost("/api/wp/create", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: raw }),
    })
      .then(handleResponse)
      .then(function (result) {
        if (result && result.item && result.item.id) {
          closeWpCreateModal();
          loadWpList();
          // Terminal muka: langsung buka terminal WP yang baru dibuat di frame muka.
          if (typeof loadTermFront === "function") {
            termFrontCurrentId = result.item.id;
            loadTermFront();
            openTermFront(result.item.id, String(result.item.name || result.item.id || ""));
            if (termFrontPanel) termFrontPanel.hidden = true;
            if (termFrontWpBtn) termFrontWpBtn.setAttribute("aria-expanded", "false");
          }
        }
      })
      .catch(function (error) {
        window.alert(error.message);
      })
      .finally(function () {
        if (wpCreateConfirm) wpCreateConfirm.disabled = false;
      });
  }

  if (wpCreateCancel) wpCreateCancel.addEventListener("click", closeWpCreateModal);
  if (wpCreateConfirm) wpCreateConfirm.addEventListener("click", submitWpCreate);
  if (wpCreateInput) {
    wpCreateInput.addEventListener("keydown", function (event) {
      if (event.key === "Enter") submitWpCreate();
    });
  }
  if (wpCreateModal) {
    wpCreateModal.addEventListener("click", function (event) {
      if (event.target === wpCreateModal) closeWpCreateModal();
    });
  }

  if (new URLSearchParams(location.search).get("wp") === "panel" && wpMenuBtn && wpPanel) {
    wpPanel.hidden = false;
    wpMenuBtn.setAttribute("aria-expanded", "true");
    loadWpList();
  }

  const requestedPage = new URLSearchParams(location.search).get("page");
  const hasPage = pages.some(function (el) {
    return el.dataset.pageContent === requestedPage;
  });
  if (hasPage && requestedPage === "olyphants-code") showProjects();
  else if (hasPage) {
    setPage(requestedPage);
    if (requestedPage === "integrasi") {
      fetchTelegramStatus();
      fetchDanaStatus();
      fetchFreeAiStatus();
    }
  } else setPage(body.dataset.page || "dashboard");
  loadUiConfig();
  renderModelOptions();
  loadProjects();
  loadLaporanStatus();
})();


