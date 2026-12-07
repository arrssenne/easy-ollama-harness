(() => {
  "use strict";

  const state = {
    settings: null,
    hardware: null,
    ollamaInfo: null,
    runningModels: [],
    models: [],
    selectedModel: "",
    selectedModelBio: null,
    messages: [],
    streaming: false,
    abortController: null,
    activeTab: "chat",
    projects: [],
    projectsWorkspaceRoot: "",
    activeProject: null,
    activeProjectChats: [],
    activeChatId: null,
    editingProjectName: null,
    pendingImages: [],
    pendingFiles: [],
    pendingWriteProposal: null,
    hfResults: [],
    hfMessages: [],
    hfStreaming: false,
    hfAbortController: null,
    hfPullAbortController: null,
  };

  const el = {
    tabButtons: document.querySelectorAll(".tab-btn[data-tab]"),
    viewChat: document.getElementById("view-chat"),
    viewProjects: document.getElementById("view-projects"),
    viewFiles: document.getElementById("view-files"),
    viewHf: document.getElementById("view-hf"),

    ollamaStatusPill: document.getElementById("ollama-status-pill"),
    ollamaStatusText: document.getElementById("ollama-status-text"),
    unloadAllBtn: document.getElementById("unload-all-btn"),
    runningModelsBadge: document.getElementById("running-models-badge"),
    refreshAllBtn: document.getElementById("refresh-all-btn"),
    openSettingsBtn: document.getElementById("open-settings-btn"),
    openSettingsHwBtn: document.getElementById("open-settings-hw-btn"),
    openAboutBtn: document.getElementById("open-about-btn"),

    activeProjectSelect: document.getElementById("active-project-select"),
    goCreateProjectBtn: document.getElementById("go-create-project-btn"),
    projectChatsPanel: document.getElementById("project-chats-panel"),
    newProjectChatBtn: document.getElementById("new-project-chat-btn"),
    projectChatsList: document.getElementById("project-chats-list"),
    syspromptPanelTitle: document.getElementById("sysprompt-panel-title"),
    saveProjectSyspromptBtn: document.getElementById("save-project-sysprompt-btn"),

    modelSelect: document.getElementById("model-select"),
    modelListHint: document.getElementById("model-list-hint"),
    unloadModelBtn: document.getElementById("unload-model-btn"),

    bioLoadingBadge: document.getElementById("bio-loading-badge"),
    modelBioEmpty: document.getElementById("model-bio-empty"),
    modelBioContent: document.getElementById("model-bio-content"),
    bioBadges: document.getElementById("bio-badges"),
    ctxWarningBanner: document.getElementById("ctx-warning-banner"),
    ctxWarningText: document.getElementById("ctx-warning-text"),
    fitCtxBtn: document.getElementById("fit-ctx-btn"),

    specArch: document.getElementById("spec-arch"),
    specParams: document.getElementById("spec-params"),
    specQuant: document.getElementById("spec-quant"),
    specMaxCtx: document.getElementById("spec-max-ctx"),
    specActiveCtx: document.getElementById("spec-active-ctx"),
    specTemp: document.getElementById("spec-temp"),
    bioSummary: document.getElementById("bio-summary"),
    bioSysDetails: document.getElementById("bio-sys-details"),
    bioSysPreview: document.getElementById("bio-sys-preview"),

    sessionSystemPrompt: document.getElementById("session-system-prompt"),
    sidebarHwSummary: document.getElementById("sidebar-hw-summary"),

    chatMessages: document.getElementById("chat-messages"),
    chatEmptyState: document.getElementById("chat-empty-state"),
    chatForm: document.getElementById("chat-form"),
    visionWarningBanner: document.getElementById("vision-warning-banner"),
    chatAttachments: document.getElementById("chat-attachments"),
    attachImageBtn: document.getElementById("attach-image-btn"),
    attachImageInput: document.getElementById("attach-image-input"),
    attachFileBtn: document.getElementById("attach-file-btn"),
    attachFileInput: document.getElementById("attach-file-input"),
    fileProposalsToggle: document.getElementById("file-proposals-toggle"),
    allowFileProposalsChk: document.getElementById("allow-file-proposals-chk"),
    chatInput: document.getElementById("chat-input"),
    sendBtn: document.getElementById("send-btn"),
    stopBtn: document.getElementById("stop-btn"),
    newChatBtn: document.getElementById("new-chat-btn"),
    streamStatusText: document.getElementById("stream-status-text"),

    settingsModal: document.getElementById("settings-modal"),
    closeSettingsBtn: document.getElementById("close-settings-btn"),
    cancelSettingsBtn: document.getElementById("cancel-settings-btn"),
    refreshHwBtn: document.getElementById("refresh-hw-btn"),
    hardwareDetails: document.getElementById("hardware-details"),
    refreshOllamaInfoBtn: document.getElementById("refresh-ollama-info-btn"),
    ollamaInfoDetails: document.getElementById("ollama-info-details"),
    settingsForm: document.getElementById("settings-form"),
    cfgOllamaUrl: document.getElementById("cfg-ollama-url"),
    cfgWorkspaceRoot: document.getElementById("cfg-workspace-root"),
    cfgWorkspaceResolved: document.getElementById("cfg-workspace-resolved"),
    cfgNumCtx: document.getElementById("cfg-num-ctx"),
    cfgTempRange: document.getElementById("cfg-temperature-range"),
    cfgTemp: document.getElementById("cfg-temperature"),
    cfgKeepAlive: document.getElementById("cfg-keep-alive"),
    settingsFeedback: document.getElementById("settings-feedback"),

    aboutModal: document.getElementById("about-modal"),
    closeAboutBtn: document.getElementById("close-about-btn"),
    closeAboutFooterBtn: document.getElementById("close-about-footer-btn"),

    projectsWorkspaceLabel: document.getElementById("projects-workspace-label"),
    refreshProjectsBtn: document.getElementById("refresh-projects-btn"),
    projectsOpenSettingsBtn: document.getElementById("projects-open-settings-btn"),
    projectFormTitle: document.getElementById("project-form-title"),
    projectForm: document.getElementById("project-form"),
    projName: document.getElementById("proj-name"),
    projDescription: document.getElementById("proj-description"),
    projDefaultModel: document.getElementById("proj-default-model"),
    projSystemPrompt: document.getElementById("proj-system-prompt"),
    projectFormFeedback: document.getElementById("project-form-feedback"),
    projectFormCancel: document.getElementById("project-form-cancel"),
    projectFormSubmit: document.getElementById("project-form-submit"),
    projectsList: document.getElementById("projects-list"),

    filesProjectLabel: document.getElementById("files-project-label"),
    refreshFilesBtn: document.getElementById("refresh-files-btn"),
    filesNoProject: document.getElementById("files-no-project"),
    filesWorkspace: document.getElementById("files-workspace"),
    projectFilesList: document.getElementById("project-files-list"),
    projectBackupsList: document.getElementById("project-backups-list"),
    fileEditorClearBtn: document.getElementById("file-editor-clear-btn"),
    fileEditorAttachBtn: document.getElementById("file-editor-attach-btn"),
    fileEditorPath: document.getElementById("file-editor-path"),
    fileEditorContent: document.getElementById("file-editor-content"),
    fileEditorFeedback: document.getElementById("file-editor-feedback"),
    fileEditorPreviewBtn: document.getElementById("file-editor-preview-btn"),

    fileConfirmModal: document.getElementById("file-confirm-modal"),
    closeFileConfirmBtn: document.getElementById("close-file-confirm-btn"),
    cancelFileConfirmBtn: document.getElementById("cancel-file-confirm-btn"),
    confirmFileMode: document.getElementById("confirm-file-mode"),
    confirmFilePath: document.getElementById("confirm-file-path"),
    confirmFileBackupNote: document.getElementById("confirm-file-backup-note"),
    confirmFileDiff: document.getElementById("confirm-file-diff"),
    confirmFileFeedback: document.getElementById("confirm-file-feedback"),
    commitFileWriteBtn: document.getElementById("commit-file-write-btn"),

    hfSearchForm: document.getElementById("hf-search-form"),
    hfQuery: document.getElementById("hf-query"),
    hfSort: document.getElementById("hf-sort"),
    hfGgufOnly: document.getElementById("hf-gguf-only"),
    hfUncensoredOnly: document.getElementById("hf-uncensored-only"),
    hfSearchBtn: document.getElementById("hf-search-btn"),
    hfPullStatus: document.getElementById("hf-pull-status"),
    hfPullText: document.getElementById("hf-pull-text"),
    hfPullBar: document.getElementById("hf-pull-bar"),
    hfPullCancelBtn: document.getElementById("hf-pull-cancel-btn"),
    hfResults: document.getElementById("hf-results"),
    hfHwBanner: document.getElementById("hf-hw-banner"),
    hfAssistantModel: document.getElementById("hf-assistant-model"),
    hfNewChatBtn: document.getElementById("hf-new-chat-btn"),
    hfChatMessages: document.getElementById("hf-chat-messages"),
    hfChatForm: document.getElementById("hf-chat-form"),
    hfChatInput: document.getElementById("hf-chat-input"),
    hfStreamStatus: document.getElementById("hf-stream-status"),
    hfStopBtn: document.getElementById("hf-stop-btn"),
    hfSendBtn: document.getElementById("hf-send-btn"),
  };

  function escapeHtml(text) {
    return String(text ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatRichText(raw) {
    const escaped = escapeHtml(raw);
    const parts = escaped.split(/```([\s\S]*?)```/g);
    return parts
      .map((part, idx) => {
        if (idx % 2 === 1) {
          const lines = part.split("\n");
          if (lines.length > 1 && /^[a-zA-Z0-9_+-]+$/.test(lines[0].trim())) {
            lines.shift();
          }
          return `<pre class="code-block"><code>${lines.join("\n").trim()}</code></pre>`;
        }
        return part.replace(/`([^`\n]+)`/g, '<code class="inline-code">$1</code>');
      })
      .join("");
  }

  function formatNumber(n) {
    if (n === null || n === undefined) return "—";
    return Number(n).toLocaleString("fr-FR");
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || `Erreur HTTP ${resp.status}`);
    }
    return data;
  }

  function renderOllamaHealth(health) {
    el.ollamaStatusPill.classList.remove("status-checking", "status-online", "status-offline");
    if (health && health.ollama_online) {
      el.ollamaStatusPill.classList.add("status-online");
      const ver = health.ollama_version ? ` v${health.ollama_version}` : "";
      el.ollamaStatusText.textContent = `Ollama en ligne${ver}`;
      el.ollamaStatusPill.title = health.ollama_base_url || "";
    } else {
      el.ollamaStatusPill.classList.add("status-offline");
      el.ollamaStatusText.textContent = "Ollama hors ligne";
      el.ollamaStatusPill.title = (health && health.error) || "Service Ollama injoignable";
    }
  }

  function renderHardware() {
    const hw = state.hardware;
    if (!hw) return;

    const ram = hw.ram || {};
    const gpus = Array.isArray(hw.gpus) ? hw.gpus : [];
    if (gpus.length > 0) {
      const g = gpus[0];
      const vramTxt =
        g.vram_total_gb !== null
          ? `${g.vram_free_gb ?? "?"} / ${g.vram_total_gb} Go VRAM libre`
          : "VRAM N/A";
      el.sidebarHwSummary.innerHTML =
        `<strong>${escapeHtml(g.name)}</strong><br>` +
        `${escapeHtml(vramTxt)} · RAM ${escapeHtml(String(ram.available_gb ?? "?"))} / ${escapeHtml(String(ram.total_gb ?? "?"))} Go`;
    } else {
      el.sidebarHwSummary.innerHTML =
        `<strong>Mode CPU</strong> · RAM ${escapeHtml(String(ram.available_gb ?? "?"))} / ${escapeHtml(String(ram.total_gb ?? "?"))} Go`;
    }

    if (gpus.length > 0) {
      const g0 = gpus[0];
      el.hfHwBanner.innerHTML =
        `Matériel : <strong>${escapeHtml(g0.name)}</strong> (${escapeHtml(String(g0.vram_free_gb ?? "?"))} / ${escapeHtml(String(g0.vram_total_gb ?? "?"))} Go VRAM) · RAM ${escapeHtml(String(ram.available_gb ?? "?"))} / ${escapeHtml(String(ram.total_gb ?? "?"))} Go`;
    } else {
      el.hfHwBanner.innerHTML =
        `Matériel : <strong>Mode CPU</strong> · RAM ${escapeHtml(String(ram.available_gb ?? "?"))} / ${escapeHtml(String(ram.total_gb ?? "?"))} Go`;
    }

    const cards = [];
    const ramPct = Math.min(100, Math.max(0, Number(ram.percent_used || 0)));
    cards.push(`
      <div class="hw-card">
        <div class="hw-title">RAM Système (${escapeHtml(String(hw.cpu_count_logical || "?"))} threads CPU)</div>
        <div class="hw-sub">${escapeHtml(String(ram.available_gb ?? "?"))} Go libres sur ${escapeHtml(String(ram.total_gb ?? "?"))} Go (${ramPct}% utilisée)</div>
        <div class="meter"><div class="meter-fill" style="width:${ramPct}%"></div></div>
      </div>
    `);

    if (gpus.length === 0) {
      cards.push(`
        <div class="hw-card">
          <div class="hw-title">GPU / VRAM</div>
          <div class="hw-sub">Aucun GPU détecté (source : ${escapeHtml(hw.gpu_detection_source || "none")}).</div>
        </div>
      `);
    } else {
      for (const gpu of gpus) {
        const usedPct =
          gpu.vram_total_mb && gpu.vram_used_mb !== null
            ? Math.min(100, Math.round((gpu.vram_used_mb / gpu.vram_total_mb) * 100))
            : 0;
        const vramLabel =
          gpu.vram_total_gb !== null
            ? `${gpu.vram_free_gb ?? "?"} Go libres / ${gpu.vram_total_gb} Go total (${gpu.vram_used_mb ?? "?"} MiB utilisés)`
            : "VRAM non rapportée par le pilote";
        const unifiedNote = gpu.unified_memory ? " (mémoire unifiée)" : "";
        cards.push(`
          <div class="hw-card">
            <div class="hw-title">${escapeHtml(gpu.name)}${unifiedNote}</div>
            <div class="hw-sub">${escapeHtml(vramLabel)}</div>
            <div class="meter"><div class="meter-fill" style="width:${usedPct}%"></div></div>
          </div>
        `);
      }
    }

    el.hardwareDetails.innerHTML = cards.join("");
  }

  function renderSettingsForm() {
    const cfg = state.settings;
    if (!cfg) return;
    el.cfgOllamaUrl.value = cfg.ollama_base_url || "";
    el.cfgWorkspaceRoot.value = cfg.workspace_root || "";
    el.cfgWorkspaceResolved.textContent = cfg.workspace_root_resolved
      ? `Chemin résolu : ${cfg.workspace_root_resolved}`
      : "";
    el.cfgNumCtx.value = cfg.num_ctx ?? 8192;
    el.cfgTempRange.value = cfg.temperature ?? 0.7;
    el.cfgTemp.value = cfg.temperature ?? 0.7;
    el.cfgKeepAlive.value = cfg.keep_alive ?? "5m";

    if (state.selectedModelBio) {
      renderModelBio(state.selectedModelBio);
    }
  }

  function renderModelBio(bio) {
    state.selectedModelBio = bio;
    if (!bio) {
      el.modelBioEmpty.classList.remove("hidden");
      el.modelBioContent.classList.add("hidden");
      return;
    }

    el.modelBioEmpty.classList.add("hidden");
    el.modelBioContent.classList.remove("hidden");

    const caps = bio.capabilities || {};
    const badges = [];
    badges.push(
      caps.vision
        ? '<span class="badge badge-emerald">Vision</span>'
        : '<span class="badge badge-muted">Texte seul</span>'
    );
    if (caps.tools) {
      badges.push('<span class="badge badge-violet">Tool calling</span>');
    }
    if (caps.thinking) {
      badges.push('<span class="badge badge-violet">Thinking</span>');
    }
    if (bio.uncensored_hint && bio.uncensored_hint.detected) {
      const terms = (bio.uncensored_hint.matched_terms || []).join(", ");
      badges.push(
        `<span class="badge badge-amber" title="${escapeHtml(bio.uncensored_hint.note || "")}">Indice Uncensored (${escapeHtml(terms)})</span>`
      );
    }
    el.bioBadges.innerHTML = badges.join("");

    const families = Array.isArray(bio.families) && bio.families.length
      ? bio.families.join(", ")
      : bio.architecture;
    el.specArch.textContent = families || "—";
    el.specParams.textContent = bio.parameter_size || "—";
    el.specQuant.textContent = bio.quantization || "—";
    el.specMaxCtx.textContent = bio.context_length ? `${formatNumber(bio.context_length)} tok` : "Inconnu";

    const activeCtx = state.settings ? state.settings.num_ctx : null;
    const activeTemp = state.settings ? state.settings.temperature : null;
    el.specActiveCtx.textContent = activeCtx ? `${formatNumber(activeCtx)} tok` : "—";
    el.specTemp.textContent = activeTemp !== null && activeTemp !== undefined ? String(activeTemp) : "—";

    if (bio.context_length && activeCtx && activeCtx > bio.context_length) {
      el.ctxWarningBanner.classList.remove("hidden");
      el.ctxWarningText.textContent =
        `Attention : num_ctx configuré (${formatNumber(activeCtx)}) dépasse le contexte max du modèle (${formatNumber(bio.context_length)}).`;
    } else {
      el.ctxWarningBanner.classList.add("hidden");
    }

    el.bioSummary.textContent = bio.summary || "";

    if (bio.system_prompt_preview) {
      el.bioSysDetails.classList.remove("hidden");
      el.bioSysPreview.textContent = bio.system_prompt_preview;
    } else {
      el.bioSysDetails.classList.add("hidden");
      el.bioSysPreview.textContent = "";
    }
    updateVisionWarning();
  }

  async function loadHealth() {
    try {
      const health = await apiJson("/api/health");
      renderOllamaHealth(health);
      return health;
    } catch (err) {
      renderOllamaHealth({ ollama_online: false, error: err.message });
      return { ollama_online: false };
    }
  }

  async function loadSettings() {
    state.settings = await apiJson("/api/settings");
    renderSettingsForm();
  }

  async function loadHardware() {
    state.hardware = await apiJson("/api/hardware");
    renderHardware();
  }

  function renderRunningModels(data) {
    const running = Array.isArray(data && data.running) ? data.running : [];
    state.runningModels = running;
    const count = running.length;
    el.runningModelsBadge.textContent = String(count);
    el.runningModelsBadge.classList.toggle("hidden", count === 0);

    if (count > 0) {
      const names = running.map((m) => `${m.name} (${m.size_vram_gb} Go VRAM)`).join(", ");
      el.unloadAllBtn.title = `Décharger tous les modèles Ollama (${data.total_vram_gb} Go VRAM) : ${names}`;
    } else {
      el.unloadAllBtn.title = "Décharge tous les modèles actifs dans Ollama pour libérer la VRAM (ex. avant d'utiliser ComfyUI)";
    }
  }

  async function loadRunningModels() {
    try {
      const data = await apiJson("/api/models/running");
      el.unloadAllBtn.disabled = false;
      renderRunningModels(data);
    } catch {
      state.runningModels = [];
      el.runningModelsBadge.classList.add("hidden");
      el.unloadAllBtn.disabled = true;
      el.unloadAllBtn.title = "Ollama est hors ligne";
    }
  }

  function renderOllamaInfo() {
    const info = state.ollamaInfo;
    if (!info) return;

    const cliVer = info.cli_version ? `v${info.cli_version}` : (info.cli_found ? "version inconnue" : "CLI introuvable");
    const srvVer = info.server_online
      ? `En ligne${info.server_version ? ` (v${info.server_version})` : ""}`
      : "Hors ligne";
    const cliPathHtml = info.cli_path
      ? `<div class="mono-path">${escapeHtml(info.cli_path)}</div>`
      : `<div class="hw-sub">Exécutable <code>ollama</code> non trouvé dans le PATH</div>`;

    const sourceLabels = {
      "env:OLLAMA_MODELS": "Variable d'environnement OLLAMA_MODELS",
      "winreg:HKCU": "Registre Windows (Utilisateur HKCU\\Environment)",
      "winreg:HKLM": "Registre Windows (Système HKLM)",
      "default:linux-service": "Dossier par défaut du service Linux",
      "default": "Dossier par défaut utilisateur",
    };
    const sourceText = sourceLabels[info.models_dir_source] || info.models_dir_source || "Inconnue";

    const sizeParts = [];
    if (info.models_blobs_gb !== null && info.models_blobs_gb !== undefined) {
      sizeParts.push(`${info.models_blobs_gb} Go dans blobs/`);
    }
    if (info.models_dir_free_gb !== null && info.models_dir_free_gb !== undefined) {
      sizeParts.push(`${info.models_dir_free_gb} Go libres sur le disque`);
    }
    if (!info.models_dir_exists) {
      sizeParts.push("dossier non encore créé");
    }

    const defaultNote =
      info.default_models_dir &&
      info.default_models_dir !== info.models_dir &&
      info.default_models_dir_exists
        ? `<div class="hw-sub" style="margin-top:6px;">Dossier par défaut aussi présent : <code>${escapeHtml(info.default_models_dir)}</code></div>`
        : "";

    el.ollamaInfoDetails.innerHTML = `
      <div class="hw-card">
        <div class="hw-title">Version d'Ollama</div>
        <div class="hw-sub">CLI : <strong>${escapeHtml(cliVer)}</strong> · Serveur : <strong>${escapeHtml(srvVer)}</strong></div>
        ${cliPathHtml}
      </div>
      <div class="hw-card">
        <div class="hw-title">Dossier d'installation des modèles</div>
        <div class="mono-path">${escapeHtml(info.models_dir || "—")}</div>
        <div class="hw-sub" style="margin-top:4px;">Source : ${escapeHtml(sourceText)}</div>
        <div class="hw-sub">${escapeHtml(sizeParts.join(" · ") || "—")}</div>
        ${defaultNote}
      </div>
    `;
  }

  async function loadOllamaInfo() {
    try {
      state.ollamaInfo = await apiJson("/api/ollama/info");
      renderOllamaInfo();
    } catch (err) {
      el.ollamaInfoDetails.innerHTML = `<div class="hw-card"><div class="hw-sub">Impossible de détecter Ollama : ${escapeHtml(err.message)}</div></div>`;
    }
  }

  async function loadModels() {
    el.modelSelect.innerHTML = '<option value="">Chargement…</option>';
    try {
      const data = await apiJson("/api/models");
      state.models = Array.isArray(data.models) ? data.models : [];
      if (state.models.length === 0) {
        el.modelSelect.innerHTML = '<option value="">Aucun modèle local installé</option>';
        el.hfAssistantModel.innerHTML = '<option value="">Aucun modèle local installé</option>';
        el.modelListHint.textContent = "Exécutez par exemple `ollama pull llama3.2` pour installer un modèle.";
        renderModelBio(null);
        return;
      }

      const optsHtml = state.models
        .map((m) => `<option value="${escapeHtml(m.name)}">${escapeHtml(m.name)} (${m.size_gb} Go)</option>`)
        .join("");
      el.modelSelect.innerHTML = optsHtml;
      const prevHfModel = el.hfAssistantModel.value;
      el.hfAssistantModel.innerHTML = optsHtml;

      const stillExists = state.models.some((m) => m.name === state.selectedModel);
      state.selectedModel = stillExists ? state.selectedModel : state.models[0].name;
      el.modelSelect.value = state.selectedModel;
      el.hfAssistantModel.value = state.models.some((m) => m.name === prevHfModel)
        ? prevHfModel
        : state.selectedModel;
      el.modelListHint.textContent = `${state.models.length} modèle(s) local(aux) disponible(s).`;
      await loadSelectedModelBio(state.selectedModel);
    } catch (err) {
      el.modelSelect.innerHTML = '<option value="">Ollama hors ligne</option>';
      el.hfAssistantModel.innerHTML = '<option value="">Ollama hors ligne</option>';
      el.modelListHint.textContent = err.message;
      renderModelBio(null);
    }
  }

  async function loadSelectedModelBio(modelName) {
    if (!modelName) {
      renderModelBio(null);
      return;
    }
    el.bioLoadingBadge.classList.remove("hidden");
    try {
      const bio = await apiJson(`/api/models/info?name=${encodeURIComponent(modelName)}`);
      renderModelBio(bio);
    } catch (err) {
      renderModelBio(null);
      el.modelBioEmpty.classList.remove("hidden");
      el.modelBioEmpty.textContent = `Impossible de lire la fiche du modèle : ${err.message}`;
    } finally {
      el.bioLoadingBadge.classList.add("hidden");
    }
  }

  function updateVisionWarning() {
    const hasImages = state.pendingImages.length > 0;
    const visionSupported = Boolean(
      state.selectedModelBio &&
        state.selectedModelBio.capabilities &&
        state.selectedModelBio.capabilities.vision
    );
    const showWarn = hasImages && state.selectedModelBio && !visionSupported;
    el.visionWarningBanner.classList.toggle("hidden", !showWarn);
  }

  function renderPendingAttachments() {
    const hasAny = state.pendingImages.length > 0 || state.pendingFiles.length > 0;
    el.chatAttachments.classList.toggle("hidden", !hasAny);
    if (!hasAny) {
      el.chatAttachments.innerHTML = "";
      updateVisionWarning();
      return;
    }

    const chips = [];
    state.pendingImages.forEach((img, idx) => {
      chips.push(`
        <div class="attachment-chip">
          <img class="attachment-thumb" src="${escapeHtml(img.dataUrl)}" alt="${escapeHtml(img.name)}" />
          <span>${escapeHtml(img.name)}</span>
          <button type="button" class="chat-history-del" data-rm-img="${idx}" title="Retirer">✕</button>
        </div>
      `);
    });
    state.pendingFiles.forEach((f, idx) => {
      const kb = Math.max(1, Math.round((f.sizeBytes || f.content.length) / 1024));
      chips.push(`
        <div class="attachment-chip">
          <span>📎 ${escapeHtml(f.name)} (${kb} Ko)</span>
          <button type="button" class="chat-history-del" data-rm-file="${idx}" title="Retirer">✕</button>
        </div>
      `);
    });
    el.chatAttachments.innerHTML = chips.join("");

    el.chatAttachments.querySelectorAll("[data-rm-img]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-rm-img"));
        state.pendingImages.splice(idx, 1);
        renderPendingAttachments();
      });
    });
    el.chatAttachments.querySelectorAll("[data-rm-file]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-rm-file"));
        state.pendingFiles.splice(idx, 1);
        renderPendingAttachments();
      });
    });
    updateVisionWarning();
  }

  async function handleAttachedFiles(fileList) {
    const files = Array.from(fileList || []);
    for (const file of files) {
      if (file.type && file.type.startsWith("image/")) {
        const dataUrl = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result || ""));
          reader.onerror = () => reject(new Error("Lecture image impossible"));
          reader.readAsDataURL(file);
        });
        state.pendingImages.push({ name: file.name, dataUrl });
      } else {
        if (file.size > 256 * 1024) {
          el.streamStatusText.textContent = `Fichier '${file.name}' trop volumineux (> 256 Ko).`;
          continue;
        }
        const text = await file.text();
        if (text.includes("\u0000")) {
          el.streamStatusText.textContent = `Fichier binaire '${file.name}' ignoré.`;
          continue;
        }
        state.pendingFiles.push({ name: file.name, content: text, sizeBytes: file.size });
      }
    }
    renderPendingAttachments();
  }

  function extractFileProposals(rawText) {
    const proposals = [];
    const regex = /```file:([^\r\n`]+)\r?\n([\s\S]*?)```/g;
    let match;
    while ((match = regex.exec(String(rawText || ""))) !== null) {
      const path = match[1].trim();
      if (path) {
        proposals.push({ path, content: match[2] });
      }
    }
    return proposals;
  }

  function renderDiffHtml(diffText) {
    if (!diffText) {
      return '<span class="muted-text">(Aucune différence textuelle ou fichier vide)</span>';
    }
    return diffText
      .split("\n")
      .map((line) => {
        const esc = escapeHtml(line);
        if (line.startsWith("+") && !line.startsWith("+++")) {
          return `<div class="diff-line-add">${esc}</div>`;
        }
        if (line.startsWith("-") && !line.startsWith("---")) {
          return `<div class="diff-line-del">${esc}</div>`;
        }
        if (line.startsWith("@@") || line.startsWith("---") || line.startsWith("+++")) {
          return `<div class="diff-line-hunk">${esc}</div>`;
        }
        return `<div>${esc}</div>`;
      })
      .join("");
  }

  function closeFileConfirmModal() {
    el.fileConfirmModal.classList.add("hidden");
    state.pendingWriteProposal = null;
  }

  async function openFileConfirmModal(projectName, relPath, newContent) {
    el.confirmFileFeedback.classList.add("hidden");
    el.confirmFileDiff.innerHTML = "Calcul de l'aperçu…";
    el.confirmFilePath.textContent = relPath;
    el.commitFileWriteBtn.disabled = true;
    el.fileConfirmModal.classList.remove("hidden");

    try {
      const preview = await apiJson(
        `/api/projects/${encodeURIComponent(projectName)}/files/preview-write`,
        {
          method: "POST",
          body: JSON.stringify({ path: relPath, content: newContent }),
        }
      );
      state.pendingWriteProposal = {
        projectName,
        path: preview.path,
        content: preview.new_content,
      };
      el.confirmFilePath.textContent = preview.path;
      el.confirmFileMode.textContent = preview.exists ? "Modification" : "Création";
      el.confirmFileMode.className = `badge ${preview.exists ? "badge-amber" : "badge-emerald"}`;
      el.confirmFileBackupNote.textContent = preview.will_backup
        ? `L'ancienne version sera copiée dans .backups/ (+${preview.lines_added} / -${preview.lines_removed} lignes).`
        : `Nouveau fichier dans files/ (+${preview.lines_added} lignes).`;
      el.confirmFileDiff.innerHTML = renderDiffHtml(preview.diff);
      el.commitFileWriteBtn.disabled = false;
    } catch (err) {
      el.confirmFileDiff.innerHTML = "";
      el.confirmFileFeedback.textContent = err.message;
      el.confirmFileFeedback.className = "alert-banner alert-error";
      el.confirmFileFeedback.classList.remove("hidden");
    }
  }

  function renderFileProposals(wrapper, assistantText) {
    const existing = wrapper.querySelector(".file-proposals-box");
    if (existing) existing.remove();
    const proposals = extractFileProposals(assistantText);
    if (proposals.length === 0) return;

    const box = document.createElement("div");
    box.className = "file-proposals-box";
    for (const prop of proposals) {
      const card = document.createElement("div");
      card.className = "file-proposal-card";
      const left = document.createElement("div");
      left.innerHTML = `<span class="muted-text small-note">Proposition fichier :</span> <span class="mono-path">${escapeHtml(prop.path)}</span>`;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-emerald btn-xs";
      btn.textContent = "Aperçu & Diff";
      btn.addEventListener("click", () => {
        if (!state.activeProject) {
          el.streamStatusText.textContent = "Sélectionnez d'abord un projet actif pour écrire un fichier.";
          return;
        }
        openFileConfirmModal(state.activeProject.name, prop.path, prop.content);
      });
      card.appendChild(left);
      card.appendChild(btn);
      box.appendChild(card);
    }
    wrapper.appendChild(box);
  }

  async function loadProjectFiles() {
    if (!state.activeProject) {
      el.filesProjectLabel.textContent = "Aucun projet sélectionné";
      el.filesNoProject.classList.remove("hidden");
      el.filesWorkspace.classList.add("hidden");
      return;
    }

    const name = state.activeProject.name;
    el.filesProjectLabel.textContent = name;
    el.filesNoProject.classList.add("hidden");
    el.filesWorkspace.classList.remove("hidden");

    const data = await apiJson(`/api/projects/${encodeURIComponent(name)}/files`);
    const files = Array.isArray(data.files) ? data.files : [];
    const backups = Array.isArray(data.backups) ? data.backups : [];

    if (files.length === 0) {
      el.projectFilesList.innerHTML = '<div class="muted-text small-note">Aucun fichier dans files/.</div>';
    } else {
      el.projectFilesList.innerHTML = files
        .map(
          (f) => `
          <div class="file-list-row">
            <button type="button" class="file-list-btn" data-open-file="${escapeHtml(f.path)}" title="${escapeHtml(f.path)}">
              ${escapeHtml(f.path)}
            </button>
            <span class="muted-text small-note">${f.size_bytes} o</span>
          </div>
        `
        )
        .join("");

      el.projectFilesList.querySelectorAll("[data-open-file]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const relPath = btn.getAttribute("data-open-file");
          try {
            const fileData = await apiJson(
              `/api/projects/${encodeURIComponent(name)}/files/read`,
              { method: "POST", body: JSON.stringify({ path: relPath }) }
            );
            el.fileEditorPath.value = fileData.path;
            el.fileEditorContent.value = fileData.content;
            el.fileEditorFeedback.classList.add("hidden");
          } catch (err) {
            el.fileEditorFeedback.textContent = err.message;
            el.fileEditorFeedback.className = "alert-banner alert-error";
            el.fileEditorFeedback.classList.remove("hidden");
          }
        });
      });
    }

    if (backups.length === 0) {
      el.projectBackupsList.innerHTML = '<div class="muted-text small-note">Aucune sauvegarde horodatée.</div>';
    } else {
      el.projectBackupsList.innerHTML = backups
        .map(
          (b) => `
          <div class="file-list-row">
            <span class="file-list-btn" title="${escapeHtml(b.path)}">${escapeHtml(b.path)}</span>
            <span class="muted-text small-note">${b.size_bytes} o</span>
          </div>
        `
        )
        .join("");
    }
  }

  function appendMessageElement(role, content = "", thinking = "", metaText = "", images = null) {
    if (el.chatEmptyState) {
      el.chatEmptyState.classList.add("hidden");
    }
    const wrapper = document.createElement("article");
    wrapper.className = `message message-${role}`;

    const roleLabel = document.createElement("div");
    roleLabel.className = "message-role";
    roleLabel.textContent = role === "user" ? "Vous" : (state.selectedModel || "Assistant");
    wrapper.appendChild(roleLabel);

    if (Array.isArray(images) && images.length > 0) {
      const imgGrid = document.createElement("div");
      imgGrid.className = "msg-images-grid";
      for (const src of images) {
        const img = document.createElement("img");
        img.className = "msg-image-preview";
        img.src = src.startsWith("data:") ? src : `data:image/png;base64,${src}`;
        img.alt = "Image jointe";
        imgGrid.appendChild(img);
      }
      wrapper.appendChild(imgGrid);
    }

    let thinkingDetails = null;
    let thinkingBody = null;
    if (role === "assistant") {
      thinkingDetails = document.createElement("details");
      thinkingDetails.className = thinking ? "thinking-box" : "thinking-box hidden";
      const summary = document.createElement("summary");
      summary.textContent = "Raisonnement (thinking)";
      thinkingBody = document.createElement("div");
      thinkingBody.className = "thinking-content";
      thinkingBody.textContent = thinking || "";
      thinkingDetails.appendChild(summary);
      thinkingDetails.appendChild(thinkingBody);
      wrapper.appendChild(thinkingDetails);
    }

    const body = document.createElement("div");
    body.className = "message-body";
    body.innerHTML = formatRichText(content);
    wrapper.appendChild(body);

    const meta = document.createElement("div");
    meta.className = metaText ? "message-meta" : "message-meta hidden";
    meta.textContent = metaText || "";
    wrapper.appendChild(meta);

    if (role === "assistant" && content) {
      renderFileProposals(wrapper, content);
    }

    el.chatMessages.appendChild(wrapper);
    el.chatMessages.scrollTop = el.chatMessages.scrollHeight;

    return { wrapper, body, thinkingDetails, thinkingBody, meta };
  }

  function clearChatCanvas() {
    if (state.streaming && state.abortController) {
      state.abortController.abort();
    }
    state.messages = [];
    state.activeChatId = null;
    el.chatMessages.innerHTML = "";
    if (el.chatEmptyState) {
      el.chatEmptyState.classList.remove("hidden");
      el.chatMessages.appendChild(el.chatEmptyState);
    }
    el.streamStatusText.textContent = "";
    renderProjectChats();
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    el.tabButtons.forEach((btn) => {
      if (!btn.disabled) {
        btn.classList.toggle("active", btn.getAttribute("data-tab") === tabName);
      }
    });
    el.viewChat.classList.toggle("hidden", tabName !== "chat");
    el.viewProjects.classList.toggle("hidden", tabName !== "projects");
    el.viewFiles.classList.toggle("hidden", tabName !== "files");
    el.viewHf.classList.toggle("hidden", tabName !== "hf");
    if (tabName === "projects") {
      loadProjects();
    } else if (tabName === "files") {
      loadProjectFiles();
    }
  }

  function renderHfResults(models) {
    state.hfResults = models;
    if (!models || models.length === 0) {
      el.hfResults.innerHTML = '<div class="empty-state" style="margin:0; max-width:none;"><h3>Aucun modèle trouvé</h3><p class="muted-text">Essayez d\'autres mots-clés ou décochez un filtre.</p></div>';
      return;
    }

    el.hfResults.innerHTML = models
      .map((m, idx) => {
        const badges = [];
        if (m.is_gguf) badges.push('<span class="badge badge-emerald">GGUF</span>');
        if (m.uncensored_hint) badges.push('<span class="badge badge-amber">Indice Uncensored</span>');
        badges.push(`<span class="badge badge-muted">⬇ ${formatNumber(m.downloads)}</span>`);
        badges.push(`<span class="badge badge-muted">♥ ${formatNumber(m.likes)}</span>`);

        return `
          <article class="hf-card">
            <div class="hf-card-head">
              <a class="about-link" href="${escapeHtml(m.hf_url)}" target="_blank" rel="noopener noreferrer">
                ${escapeHtml(m.id)}
              </a>
              <div class="badges-row" style="margin-bottom:0;">${badges.join("")}</div>
            </div>
            <div class="hf-cmd-row">
              <code id="hf-cmd-${idx}">${escapeHtml(m.ollama_run_cmd)}</code>
              <input class="hf-quant-input" type="text" data-hf-quant="${idx}" placeholder="tag ex. Q4_K_M" title="Optionnel : tag de quantification GGUF" />
              <button type="button" class="btn btn-ghost btn-xs" data-hf-copy="${idx}">Copier</button>
              <button type="button" class="btn btn-emerald btn-xs" data-hf-pull="${idx}">⬇ Pull Ollama</button>
            </div>
          </article>
        `;
      })
      .join("");

    el.hfResults.querySelectorAll("[data-hf-quant]").forEach((input) => {
      input.addEventListener("input", () => {
        const idx = Number(input.getAttribute("data-hf-quant"));
        const m = state.hfResults[idx];
        const tag = input.value.trim();
        const target = tag ? `${m.ollama_pull_target}:${tag}` : m.ollama_pull_target;
        const codeEl = document.getElementById(`hf-cmd-${idx}`);
        if (codeEl) codeEl.textContent = `ollama run ${target}`;
      });
    });

    el.hfResults.querySelectorAll("[data-hf-copy]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const idx = Number(btn.getAttribute("data-hf-copy"));
        const codeEl = document.getElementById(`hf-cmd-${idx}`);
        if (codeEl && navigator.clipboard) {
          await navigator.clipboard.writeText(codeEl.textContent);
          btn.textContent = "Copié ✓";
          setTimeout(() => { btn.textContent = "Copier"; }, 1400);
        }
      });
    });

    el.hfResults.querySelectorAll("[data-hf-pull]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-hf-pull"));
        const m = state.hfResults[idx];
        const quantInput = el.hfResults.querySelector(`[data-hf-quant="${idx}"]`);
        const tag = quantInput ? quantInput.value.trim() : "";
        const target = tag ? `${m.ollama_pull_target}:${tag}` : m.ollama_pull_target;
        startHfPull(target);
      });
    });
  }

  async function runHfSearch() {
    el.hfSearchBtn.disabled = true;
    el.hfResults.innerHTML = '<div class="muted-text">Recherche sur Hugging Face…</div>';
    try {
      const params = new URLSearchParams({
        q: el.hfQuery.value.trim(),
        gguf_only: String(el.hfGgufOnly.checked),
        uncensored_only: String(el.hfUncensoredOnly.checked),
        sort: el.hfSort.value,
        limit: "20",
      });
      const data = await apiJson(`/api/hf/search?${params.toString()}`);
      renderHfResults(data.models || []);
    } catch (err) {
      el.hfResults.innerHTML = `<div class="alert-banner alert-error">${escapeHtml(err.message)}</div>`;
    } finally {
      el.hfSearchBtn.disabled = false;
    }
  }

  async function startHfPull(targetModel) {
    if (state.hfPullAbortController) {
      state.hfPullAbortController.abort();
    }
    const controller = new AbortController();
    state.hfPullAbortController = controller;
    el.hfPullStatus.className = "alert-banner alert-warning";
    el.hfPullStatus.classList.remove("hidden");
    el.hfPullText.textContent = `Démarrage de ollama pull ${targetModel}…`;
    el.hfPullBar.style.width = "0%";

    try {
      const resp = await fetch("/api/models/pull", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({ model: targetModel }),
      });
      if (!resp.ok || !resp.body) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || `Erreur HTTP ${resp.status}`);
      }
      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          const t = line.trim();
          if (!t) continue;
          let evt;
          try { evt = JSON.parse(t); } catch { continue; }
          if (evt.type === "progress") {
            const pct = evt.percent !== null && evt.percent !== undefined ? ` (${evt.percent}%)` : "";
            el.hfPullText.textContent = `${targetModel} : ${evt.status}${pct}`;
            if (evt.percent !== null && evt.percent !== undefined) {
              el.hfPullBar.style.width = `${Math.min(100, evt.percent)}%`;
            }
          } else if (evt.type === "done") {
            el.hfPullStatus.className = "alert-banner alert-success";
            el.hfPullText.textContent = `Téléchargement terminé : ${evt.model}`;
            el.hfPullBar.style.width = "100%";
            await loadModels();
          } else if (evt.type === "error") {
            throw new Error(evt.detail || "Erreur pull Ollama");
          }
        }
      }
    } catch (err) {
      if (err.name === "AbortError") {
        el.hfPullText.textContent = `Téléchargement annulé (${targetModel}).`;
      } else {
        el.hfPullStatus.className = "alert-banner alert-error";
        el.hfPullText.textContent = `Échec du téléchargement : ${err.message}`;
      }
    } finally {
      state.hfPullAbortController = null;
    }
  }

  function renderHfSearchSuggestions(wrapper, text) {
    const existing = wrapper.querySelector(".hf-search-suggest-row");
    if (existing) existing.remove();
    const regex = /\[HF_SEARCH:\s*([^\]]+)\]/gi;
    const queries = [];
    let match;
    while ((match = regex.exec(String(text || ""))) !== null) {
      const q = match[1].trim();
      if (q && !queries.includes(q)) queries.push(q);
    }
    if (queries.length === 0) return;

    const row = document.createElement("div");
    row.className = "hf-search-suggest-row";
    for (const q of queries) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-emerald btn-xs";
      btn.textContent = `🔍 Rechercher "${q}"`;
      btn.addEventListener("click", () => {
        el.hfQuery.value = q;
        runHfSearch();
      });
      row.appendChild(btn);
    }
    wrapper.appendChild(row);
  }

  function appendHfMessage(role, content = "") {
    const wrapper = document.createElement("article");
    wrapper.className = `message message-${role}`;
    const roleLabel = document.createElement("div");
    roleLabel.className = "message-role";
    roleLabel.textContent = role === "user" ? "Vous" : (el.hfAssistantModel.value || "Conseiller");
    const body = document.createElement("div");
    body.className = "message-body";
    body.innerHTML = formatRichText(content);
    wrapper.appendChild(roleLabel);
    wrapper.appendChild(body);
    el.hfChatMessages.appendChild(wrapper);
    el.hfChatMessages.scrollTop = el.hfChatMessages.scrollHeight;
    return { wrapper, body };
  }

  async function sendHfAdvisorMessage(text) {
    if (state.hfStreaming) return;
    const model = el.hfAssistantModel.value;
    if (!model) {
      el.hfStreamStatus.textContent = "Aucun modèle Ollama local sélectionné.";
      return;
    }
    state.hfMessages.push({ role: "user", content: text });
    appendHfMessage("user", text);
    const slot = appendHfMessage("assistant", "");
    let assistantText = "";

    const controller = new AbortController();
    state.hfAbortController = controller;
    state.hfStreaming = true;
    el.hfSendBtn.disabled = true;
    el.hfStopBtn.disabled = false;
    el.hfStreamStatus.textContent = "Analyse matériel & modèles…";

    try {
      const resp = await fetch("/api/hf/assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          model,
          messages: state.hfMessages,
          search_results: state.hfResults.slice(0, 10),
        }),
      });
      if (!resp.ok || !resp.body) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || `Erreur HTTP ${resp.status}`);
      }
      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          const t = line.trim();
          if (!t) continue;
          let evt;
          try { evt = JSON.parse(t); } catch { continue; }
          if (evt.type === "token" && evt.content) {
            assistantText += evt.content;
            slot.body.innerHTML = formatRichText(assistantText);
            el.hfChatMessages.scrollTop = el.hfChatMessages.scrollHeight;
          } else if (evt.type === "error") {
            throw new Error(evt.detail || "Erreur conseiller IA");
          }
        }
      }
      if (assistantText) {
        state.hfMessages.push({ role: "assistant", content: assistantText });
        renderHfSearchSuggestions(slot.wrapper, assistantText);
      }
    } catch (err) {
      if (err.name === "AbortError") {
        assistantText += assistantText ? "\n\n[Interrompu]" : "[Interrompu]";
        slot.body.innerHTML = formatRichText(assistantText);
      } else {
        slot.body.innerHTML = `<span class="muted-text">Erreur : ${escapeHtml(err.message)}</span>`;
      }
    } finally {
      state.hfAbortController = null;
      state.hfStreaming = false;
      el.hfSendBtn.disabled = false;
      el.hfStopBtn.disabled = true;
      el.hfStreamStatus.textContent = "";
    }
  }

  function showProjectFormFeedback(message, isError = false) {
    if (!message) {
      el.projectFormFeedback.classList.add("hidden");
      return;
    }
    el.projectFormFeedback.textContent = message;
    el.projectFormFeedback.className = `alert-banner ${isError ? "alert-error" : "alert-success"}`;
    el.projectFormFeedback.classList.remove("hidden");
  }

  function resetProjectForm() {
    state.editingProjectName = null;
    el.projectFormTitle.textContent = "Créer un projet";
    el.projName.value = "";
    el.projName.readOnly = false;
    el.projDescription.value = "";
    el.projDefaultModel.value = "";
    el.projSystemPrompt.value = "";
    el.projectFormSubmit.textContent = "Créer le projet";
    el.projectFormCancel.classList.add("hidden");
  }

  function startEditingProject(project) {
    state.editingProjectName = project.name;
    el.projectFormTitle.textContent = `Modifier : ${project.name}`;
    el.projName.value = project.name;
    el.projName.readOnly = true;
    el.projDescription.value = project.description || "";
    el.projDefaultModel.value = project.default_model || "";
    el.projSystemPrompt.value = project.system_prompt || "";
    el.projectFormSubmit.textContent = "Enregistrer les modifications";
    el.projectFormCancel.classList.remove("hidden");
    showProjectFormFeedback("");
  }

  function renderProjectsUI() {
    el.projectsWorkspaceLabel.textContent = state.projectsWorkspaceRoot || "—";

    const activeName = state.activeProject ? state.activeProject.name : "";
    const options = ['<option value="">— Session libre (sans projet) —</option>'];
    for (const p of state.projects) {
      options.push(
        `<option value="${escapeHtml(p.name)}">${escapeHtml(p.name)} (${p.chat_count} chat(s))</option>`
      );
    }
    el.activeProjectSelect.innerHTML = options.join("");
    el.activeProjectSelect.value = activeName;

    if (state.projects.length === 0) {
      el.projectsList.innerHTML = `
        <div class="empty-state" style="margin:0; max-width:none;">
          <div class="empty-icon">◈</div>
          <h3>Aucun projet dans ce dossier</h3>
          <p class="muted-text">Créez votre premier projet avec le formulaire à gauche pour organiser vos conversations et prompts système.</p>
        </div>
      `;
      return;
    }

    el.projectsList.innerHTML = state.projects
      .map((p) => {
        const isCurrent = activeName === p.name;
        const sysPreview = p.system_prompt
          ? `<pre class="project-card-sys">${escapeHtml(p.system_prompt)}</pre>`
          : '<p class="muted-text small-note">Aucun system prompt défini.</p>';
        const modelBadge = p.default_model
          ? `<span class="badge badge-violet">${escapeHtml(p.default_model)}</span>`
          : "";
        return `
          <article class="project-card ${isCurrent ? "active" : ""}">
            <div class="project-card-top">
              <h3>${escapeHtml(p.name)}</h3>
              <span class="badge ${isCurrent ? "badge-emerald" : "badge-muted"}">${isCurrent ? "Actif" : `${p.chat_count} chat(s)`}</span>
            </div>
            <p class="project-card-desc">${escapeHtml(p.description || "Aucune description.")}</p>
            <div class="badges-row" style="margin-bottom:0;">
              <span class="badge badge-muted">${p.chat_count} conversation(s)</span>
              <span class="badge badge-muted">${p.file_count} fichier(s)</span>
              ${modelBadge}
            </div>
            ${sysPreview}
            <div class="mono-path">${escapeHtml(p.path || "")}</div>
            <div class="project-card-actions">
              <button class="btn btn-primary btn-sm" type="button" data-open-project="${escapeHtml(p.name)}">Ouvrir dans le Chat</button>
              <button class="btn btn-secondary btn-sm" type="button" data-edit-project="${escapeHtml(p.name)}">Éditer</button>
            </div>
          </article>
        `;
      })
      .join("");

    el.projectsList.querySelectorAll("[data-open-project]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const name = btn.getAttribute("data-open-project");
        await selectProject(name);
        switchTab("chat");
      });
    });

    el.projectsList.querySelectorAll("[data-edit-project]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const name = btn.getAttribute("data-edit-project");
        const found = state.projects.find((p) => p.name === name);
        if (found) startEditingProject(found);
      });
    });
  }

  async function loadProjects() {
    const data = await apiJson("/api/projects");
    state.projects = Array.isArray(data.projects) ? data.projects : [];
    state.projectsWorkspaceRoot = data.workspace_root || "";

    if (state.activeProject) {
      const stillPresent = state.projects.find((p) => p.name === state.activeProject.name);
      if (!stillPresent) {
        await selectProject("");
        return;
      }
      state.activeProject = stillPresent;
    }
    renderProjectsUI();
  }

  function renderProjectChats() {
    if (!state.activeProject) {
      el.projectChatsPanel.classList.add("hidden");
      el.projectChatsList.innerHTML = "";
      return;
    }

    el.projectChatsPanel.classList.remove("hidden");
    if (state.activeProjectChats.length === 0) {
      el.projectChatsList.innerHTML = '<div class="muted-text small-note">Aucune conversation sauvegardée.</div>';
      return;
    }

    el.projectChatsList.innerHTML = state.activeProjectChats
      .map((c) => {
        const isActive = state.activeChatId === c.id;
        return `
          <div class="chat-history-item ${isActive ? "active" : ""}">
            <button type="button" class="chat-history-open" data-chat-id="${escapeHtml(c.id)}" title="${escapeHtml(c.title)}">
              <span class="chat-history-title">${escapeHtml(c.title)}</span>
              <span class="chat-history-meta">${c.message_count} msg · ${escapeHtml(c.model || "modèle libre")}</span>
            </button>
            <button type="button" class="chat-history-del" data-del-chat="${escapeHtml(c.id)}" title="Supprimer cette conversation">✕</button>
          </div>
        `;
      })
      .join("");

    el.projectChatsList.querySelectorAll("[data-chat-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const chatId = btn.getAttribute("data-chat-id");
        if (state.activeProject && chatId) {
          await loadChat(state.activeProject.name, chatId);
        }
      });
    });

    el.projectChatsList.querySelectorAll("[data-del-chat]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const chatId = btn.getAttribute("data-del-chat");
        if (state.activeProject && chatId) {
          await deleteProjectChat(chatId);
        }
      });
    });
  }

  async function loadProjectChats(projectName) {
    const data = await apiJson(`/api/projects/${encodeURIComponent(projectName)}/chats`);
    state.activeProjectChats = Array.isArray(data.chats) ? data.chats : [];
    renderProjectChats();
  }

  async function selectProject(projectName) {
    if (!projectName) {
      state.activeProject = null;
      state.activeProjectChats = [];
      el.syspromptPanelTitle.textContent = "System prompt (session)";
      el.saveProjectSyspromptBtn.classList.add("hidden");
      el.fileProposalsToggle.classList.add("hidden");
      el.allowFileProposalsChk.checked = false;
      el.sessionSystemPrompt.value = "";
      clearChatCanvas();
      renderProjectsUI();
      if (state.activeTab === "files") loadProjectFiles();
      return;
    }

    const proj = await apiJson(`/api/projects/${encodeURIComponent(projectName)}`);
    state.activeProject = proj;
    el.syspromptPanelTitle.textContent = "System prompt (projet)";
    el.saveProjectSyspromptBtn.classList.remove("hidden");
    el.fileProposalsToggle.classList.remove("hidden");
    el.sessionSystemPrompt.value = proj.system_prompt || "";

    if (proj.default_model && state.models.some((m) => m.name === proj.default_model)) {
      state.selectedModel = proj.default_model;
      el.modelSelect.value = proj.default_model;
      await loadSelectedModelBio(proj.default_model);
    }

    clearChatCanvas();
    renderProjectsUI();
    await loadProjectChats(proj.name);
    if (state.activeTab === "files") await loadProjectFiles();
  }

  async function loadChat(projectName, chatId) {
    const chat = await apiJson(
      `/api/projects/${encodeURIComponent(projectName)}/chats/${encodeURIComponent(chatId)}`
    );
    clearChatCanvas();
    state.activeChatId = chat.id;
    state.messages = Array.isArray(chat.messages) ? chat.messages : [];

    if (chat.model && state.models.some((m) => m.name === chat.model)) {
      state.selectedModel = chat.model;
      el.modelSelect.value = chat.model;
      await loadSelectedModelBio(chat.model);
    }

    for (const msg of state.messages) {
      appendMessageElement(msg.role, msg.content, msg.thinking || "", msg.meta || "", msg.images || null);
    }
    renderProjectChats();
  }

  async function persistCurrentChat() {
    if (!state.activeProject || state.messages.length === 0) return;
    const projectName = state.activeProject.name;
    try {
      if (!state.activeChatId) {
        const created = await apiJson(
          `/api/projects/${encodeURIComponent(projectName)}/chats`,
          {
            method: "POST",
            body: JSON.stringify({ model: state.selectedModel || "" }),
          }
        );
        state.activeChatId = created.id;
      }

      await apiJson(
        `/api/projects/${encodeURIComponent(projectName)}/chats/${encodeURIComponent(state.activeChatId)}`,
        {
          method: "PUT",
          body: JSON.stringify({
            messages: state.messages,
            model: state.selectedModel || "",
          }),
        }
      );
      await Promise.all([loadProjectChats(projectName), loadProjects()]);
    } catch (err) {
      el.streamStatusText.textContent = `Erreur sauvegarde chat : ${err.message}`;
    }
  }

  async function deleteProjectChat(chatId) {
    if (!state.activeProject) return;
    const projectName = state.activeProject.name;
    await apiJson(
      `/api/projects/${encodeURIComponent(projectName)}/chats/${encodeURIComponent(chatId)}`,
      { method: "DELETE" }
    );
    if (state.activeChatId === chatId) {
      clearChatCanvas();
    }
    await Promise.all([loadProjectChats(projectName), loadProjects()]);
  }

  function setStreamingUi(active) {
    state.streaming = active;
    el.sendBtn.disabled = active;
    el.stopBtn.disabled = !active;
    el.modelSelect.disabled = active;
    el.streamStatusText.textContent = active ? "Génération en cours…" : "";
  }

  async function sendChatMessage(text) {
    if (state.streaming) return;
    if (!state.selectedModel) {
      el.streamStatusText.textContent = "Sélectionnez d'abord un modèle Ollama.";
      return;
    }

    let fullContent = text;
    if (state.pendingFiles.length > 0) {
      const blocks = state.pendingFiles.map(
        (f) => `[Fichier joint : ${f.name}]\n\`\`\`\n${f.content}\n\`\`\``
      );
      fullContent = (text ? `${text}\n\n` : "") + blocks.join("\n\n");
    }

    const attachedImages = state.pendingImages.map((img) => img.dataUrl);
    const userMsg = { role: "user", content: fullContent };
    if (attachedImages.length > 0) {
      userMsg.images = attachedImages;
    }

    state.pendingImages = [];
    state.pendingFiles = [];
    renderPendingAttachments();

    state.messages.push(userMsg);
    appendMessageElement("user", fullContent, "", "", attachedImages);

    const assistantSlot = appendMessageElement("assistant", "");
    let assistantText = "";
    let assistantThinking = "";
    let assistantMeta = "";

    const controller = new AbortController();
    state.abortController = controller;
    setStreamingUi(true);

    try {
      const resp = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          model: state.selectedModel,
          messages: state.messages,
          project_name: state.activeProject ? state.activeProject.name : null,
          system_prompt: el.sessionSystemPrompt.value.trim() || null,
          allow_file_proposals: Boolean(state.activeProject && el.allowFileProposalsChk.checked),
        }),
      });

      if (!resp.ok || !resp.body) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || `Erreur HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed) continue;
          let evt;
          try {
            evt = JSON.parse(trimmed);
          } catch {
            continue;
          }

          if (evt.type === "token") {
            if (evt.thinking) {
              assistantThinking += evt.thinking;
              assistantSlot.thinkingDetails.classList.remove("hidden");
              assistantSlot.thinkingBody.textContent = assistantThinking;
            }
            if (evt.content) {
              assistantText += evt.content;
              assistantSlot.body.innerHTML = formatRichText(assistantText);
            }
            el.chatMessages.scrollTop = el.chatMessages.scrollHeight;
          } else if (evt.type === "done") {
            const pieces = [];
            if (evt.eval_count) pieces.push(`${evt.eval_count} tokens`);
            if (evt.tokens_per_sec) pieces.push(`${evt.tokens_per_sec} tok/s`);
            if (evt.total_duration_ms) pieces.push(`${Math.round(evt.total_duration_ms)} ms`);
            if (pieces.length > 0) {
              assistantMeta = pieces.join(" · ");
              assistantSlot.meta.textContent = assistantMeta;
              assistantSlot.meta.classList.remove("hidden");
            }
          } else if (evt.type === "error") {
            throw new Error(evt.detail || "Erreur Ollama");
          }
        }
      }

      if (assistantText) {
        const msgObj = { role: "assistant", content: assistantText };
        if (assistantThinking) msgObj.thinking = assistantThinking;
        if (assistantMeta) msgObj.meta = assistantMeta;
        state.messages.push(msgObj);
        renderFileProposals(assistantSlot.wrapper, assistantText);
      }
    } catch (err) {
      if (err.name === "AbortError") {
        const suffix = assistantText ? "\n\n[Génération interrompue]" : "[Génération interrompue]";
        assistantText += suffix;
        assistantSlot.body.innerHTML = formatRichText(assistantText);
        if (assistantText.trim()) {
          const msgObj = { role: "assistant", content: assistantText };
          if (assistantThinking) msgObj.thinking = assistantThinking;
          state.messages.push(msgObj);
        }
      } else {
        assistantSlot.body.innerHTML = `<span class="muted-text">Erreur : ${escapeHtml(err.message)}</span>`;
      }
    } finally {
      state.abortController = null;
      setStreamingUi(false);
      await persistCurrentChat();
      await Promise.all([loadRunningModels(), loadHardware()]);
    }
  }

  function openSettingsModal() {
    el.settingsFeedback.classList.add("hidden");
    el.settingsModal.classList.remove("hidden");
    loadOllamaInfo();
  }

  function closeSettingsModal() {
    el.settingsModal.classList.add("hidden");
  }

  function openAboutModal() {
    el.aboutModal.classList.remove("hidden");
  }

  function closeAboutModal() {
    el.aboutModal.classList.add("hidden");
  }

  function showSettingsFeedback(message, isError = false) {
    el.settingsFeedback.textContent = message;
    el.settingsFeedback.className = `alert-banner ${isError ? "alert-error" : "alert-success"}`;
    el.settingsFeedback.classList.remove("hidden");
  }

  // Événements UI
  el.tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!btn.disabled) switchTab(btn.getAttribute("data-tab"));
    });
  });

  el.goCreateProjectBtn.addEventListener("click", () => {
    resetProjectForm();
    switchTab("projects");
  });

  el.activeProjectSelect.addEventListener("change", async (evt) => {
    await selectProject(evt.target.value);
  });

  el.newProjectChatBtn.addEventListener("click", () => {
    clearChatCanvas();
  });

  el.saveProjectSyspromptBtn.addEventListener("click", async () => {
    if (!state.activeProject) return;
    try {
      const updated = await apiJson(
        `/api/projects/${encodeURIComponent(state.activeProject.name)}`,
        {
          method: "PUT",
          body: JSON.stringify({ system_prompt: el.sessionSystemPrompt.value.trim() }),
        }
      );
      state.activeProject = updated;
      await loadProjects();
      el.streamStatusText.textContent = `System prompt sauvegardé dans ${updated.name}/project.json.`;
    } catch (err) {
      el.streamStatusText.textContent = `Erreur sauvegarde system prompt : ${err.message}`;
    }
  });

  el.refreshProjectsBtn.addEventListener("click", loadProjects);
  el.projectsOpenSettingsBtn.addEventListener("click", openSettingsModal);
  el.projectFormCancel.addEventListener("click", resetProjectForm);

  el.projectForm.addEventListener("submit", async (evt) => {
    evt.preventDefault();
    showProjectFormFeedback("");
    try {
      if (state.editingProjectName) {
        const updated = await apiJson(
          `/api/projects/${encodeURIComponent(state.editingProjectName)}`,
          {
            method: "PUT",
            body: JSON.stringify({
              description: el.projDescription.value.trim(),
              default_model: el.projDefaultModel.value.trim(),
              system_prompt: el.projSystemPrompt.value.trim(),
            }),
          }
        );
        if (state.activeProject && state.activeProject.name === updated.name) {
          state.activeProject = updated;
          el.sessionSystemPrompt.value = updated.system_prompt || "";
        }
        resetProjectForm();
        await loadProjects();
        showProjectFormFeedback(`Projet '${updated.name}' mis à jour.`, false);
      } else {
        const created = await apiJson("/api/projects", {
          method: "POST",
          body: JSON.stringify({
            name: el.projName.value.trim(),
            description: el.projDescription.value.trim(),
            default_model: el.projDefaultModel.value.trim(),
            system_prompt: el.projSystemPrompt.value.trim(),
          }),
        });
        resetProjectForm();
        await loadProjects();
        showProjectFormFeedback(`Projet '${created.name}' créé dans workspace_root.`, false);
      }
    } catch (err) {
      showProjectFormFeedback(err.message, true);
    }
  });

  el.refreshAllBtn.addEventListener("click", async () => {
    await Promise.all([loadHealth(), loadSettings(), loadHardware(), loadOllamaInfo(), loadRunningModels(), loadProjects()]);
    await loadModels();
  });

  el.unloadAllBtn.addEventListener("click", async () => {
    if (state.streaming && state.abortController) {
      state.abortController.abort();
    }
    el.unloadAllBtn.disabled = true;
    el.streamStatusText.textContent = "Déchargement complet de la VRAM Ollama…";
    try {
      const res = await apiJson("/api/models/unload-all", { method: "POST" });
      if (res.already_empty) {
        el.streamStatusText.textContent = "Mémoire Ollama déjà vide (aucun modèle actif).";
      } else {
        const listTxt = (res.unloaded_models || []).join(", ");
        el.streamStatusText.textContent = `VRAM Ollama vidée (${res.count} modèle(s) déchargé(s) : ${listTxt}). Prêt pour ComfyUI.`;
      }
    } catch (err) {
      el.streamStatusText.textContent = `Erreur vidage VRAM Ollama : ${err.message}`;
    } finally {
      await Promise.all([loadRunningModels(), loadHardware()]);
    }
  });

  el.openSettingsBtn.addEventListener("click", openSettingsModal);
  el.openSettingsHwBtn.addEventListener("click", openSettingsModal);
  el.closeSettingsBtn.addEventListener("click", closeSettingsModal);
  el.cancelSettingsBtn.addEventListener("click", closeSettingsModal);
  el.settingsModal.addEventListener("click", (evt) => {
    if (evt.target === el.settingsModal) closeSettingsModal();
  });

  el.openAboutBtn.addEventListener("click", openAboutModal);
  el.closeAboutBtn.addEventListener("click", closeAboutModal);
  el.closeAboutFooterBtn.addEventListener("click", closeAboutModal);
  el.aboutModal.addEventListener("click", (evt) => {
    if (evt.target === el.aboutModal) closeAboutModal();
  });

  document.addEventListener("keydown", (evt) => {
    if (evt.key === "Escape") {
      if (!el.fileConfirmModal.classList.contains("hidden")) closeFileConfirmModal();
      if (!el.aboutModal.classList.contains("hidden")) closeAboutModal();
      if (!el.settingsModal.classList.contains("hidden")) closeSettingsModal();
    }
  });

  el.attachImageBtn.addEventListener("click", () => el.attachImageInput.click());
  el.attachFileBtn.addEventListener("click", () => el.attachFileInput.click());
  el.attachImageInput.addEventListener("change", async (evt) => {
    await handleAttachedFiles(evt.target.files);
    evt.target.value = "";
  });
  el.attachFileInput.addEventListener("change", async (evt) => {
    await handleAttachedFiles(evt.target.files);
    evt.target.value = "";
  });

  el.chatForm.addEventListener("dragover", (evt) => {
    evt.preventDefault();
    el.chatForm.classList.add("drag-over");
  });
  el.chatForm.addEventListener("dragleave", () => {
    el.chatForm.classList.remove("drag-over");
  });
  el.chatForm.addEventListener("drop", async (evt) => {
    evt.preventDefault();
    el.chatForm.classList.remove("drag-over");
    if (evt.dataTransfer && evt.dataTransfer.files) {
      await handleAttachedFiles(evt.dataTransfer.files);
    }
  });

  el.refreshFilesBtn.addEventListener("click", loadProjectFiles);
  el.fileEditorClearBtn.addEventListener("click", () => {
    el.fileEditorPath.value = "";
    el.fileEditorContent.value = "";
    el.fileEditorFeedback.classList.add("hidden");
  });
  el.fileEditorAttachBtn.addEventListener("click", () => {
    const content = el.fileEditorContent.value;
    const name = el.fileEditorPath.value.trim() || "extrait.txt";
    if (!content.trim()) return;
    state.pendingFiles.push({ name, content, sizeBytes: content.length });
    renderPendingAttachments();
    switchTab("chat");
  });
  el.fileEditorPreviewBtn.addEventListener("click", () => {
    if (!state.activeProject) return;
    const relPath = el.fileEditorPath.value.trim();
    if (!relPath) {
      el.fileEditorFeedback.textContent = "Indiquez un chemin relatif (ex. notes/test.md).";
      el.fileEditorFeedback.className = "alert-banner alert-error";
      el.fileEditorFeedback.classList.remove("hidden");
      return;
    }
    openFileConfirmModal(state.activeProject.name, relPath, el.fileEditorContent.value);
  });

  el.closeFileConfirmBtn.addEventListener("click", closeFileConfirmModal);
  el.cancelFileConfirmBtn.addEventListener("click", closeFileConfirmModal);
  el.fileConfirmModal.addEventListener("click", (evt) => {
    if (evt.target === el.fileConfirmModal) closeFileConfirmModal();
  });
  el.commitFileWriteBtn.addEventListener("click", async () => {
    const prop = state.pendingWriteProposal;
    if (!prop) return;
    el.commitFileWriteBtn.disabled = true;
    try {
      const res = await apiJson(
        `/api/projects/${encodeURIComponent(prop.projectName)}/files/commit-write`,
        {
          method: "POST",
          body: JSON.stringify({ path: prop.path, content: prop.content }),
        }
      );
      closeFileConfirmModal();
      const backupNote = res.backup_path ? ` (backup : .backups/${res.backup_path})` : "";
      el.streamStatusText.textContent = `Fichier enregistré : files/${res.path}${backupNote}`;
      if (state.activeTab === "files") {
        el.fileEditorFeedback.textContent = `Fichier enregistré : files/${res.path}${backupNote}`;
        el.fileEditorFeedback.className = "alert-banner alert-success";
        el.fileEditorFeedback.classList.remove("hidden");
        await loadProjectFiles();
      }
      await loadProjects();
    } catch (err) {
      el.confirmFileFeedback.textContent = err.message;
      el.confirmFileFeedback.className = "alert-banner alert-error";
      el.confirmFileFeedback.classList.remove("hidden");
      el.commitFileWriteBtn.disabled = false;
    }
  });

  el.refreshHwBtn.addEventListener("click", loadHardware);
  el.refreshOllamaInfoBtn.addEventListener("click", loadOllamaInfo);

  el.modelSelect.addEventListener("change", async (evt) => {
    state.selectedModel = evt.target.value;
    await loadSelectedModelBio(state.selectedModel);
  });

  el.unloadModelBtn.addEventListener("click", async () => {
    if (!state.selectedModel) return;
    el.streamStatusText.textContent = `Déchargement de ${state.selectedModel}…`;
    try {
      await apiJson("/api/models/unload", {
        method: "POST",
        body: JSON.stringify({ model: state.selectedModel }),
      });
      el.streamStatusText.textContent = `Modèle ${state.selectedModel} déchargé de la VRAM.`;
      await Promise.all([loadRunningModels(), loadHardware()]);
    } catch (err) {
      el.streamStatusText.textContent = `Erreur déchargement : ${err.message}`;
    }
  });

  el.fitCtxBtn.addEventListener("click", async () => {
    const maxCtx = state.selectedModelBio && state.selectedModelBio.context_length;
    if (!maxCtx) return;
    try {
      state.settings = await apiJson("/api/settings", {
        method: "PUT",
        body: JSON.stringify({ num_ctx: maxCtx }),
      });
      renderSettingsForm();
      el.streamStatusText.textContent = `num_ctx ajusté à ${formatNumber(maxCtx)}.`;
    } catch (err) {
      el.streamStatusText.textContent = `Impossible d'ajuster num_ctx : ${err.message}`;
    }
  });

  document.querySelectorAll("[data-ctx]").forEach((btn) => {
    btn.addEventListener("click", () => {
      el.cfgNumCtx.value = btn.getAttribute("data-ctx");
    });
  });

  el.cfgTempRange.addEventListener("input", () => {
    el.cfgTemp.value = el.cfgTempRange.value;
  });

  el.cfgTemp.addEventListener("input", () => {
    el.cfgTempRange.value = el.cfgTemp.value;
  });

  el.settingsForm.addEventListener("submit", async (evt) => {
    evt.preventDefault();
    try {
      const payload = {
        ollama_base_url: el.cfgOllamaUrl.value.trim(),
        workspace_root: el.cfgWorkspaceRoot.value.trim(),
        num_ctx: Number(el.cfgNumCtx.value),
        temperature: Number(el.cfgTemp.value),
        keep_alive: el.cfgKeepAlive.value.trim(),
      };
      state.settings = await apiJson("/api/settings", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      renderSettingsForm();
      showSettingsFeedback("Paramètres enregistrés dans config.json.", false);
      await loadHealth();
      await loadProjects();
      await loadModels();
    } catch (err) {
      showSettingsFeedback(err.message, true);
    }
  });

  el.chatForm.addEventListener("submit", async (evt) => {
    evt.preventDefault();
    const text = el.chatInput.value.trim();
    if ((!text && state.pendingImages.length === 0 && state.pendingFiles.length === 0) || state.streaming) return;
    el.chatInput.value = "";
    await sendChatMessage(text);
  });

  el.chatInput.addEventListener("keydown", (evt) => {
    if (evt.key === "Enter" && !evt.shiftKey) {
      evt.preventDefault();
      el.chatForm.requestSubmit();
    }
  });

  el.stopBtn.addEventListener("click", () => {
    if (state.abortController) {
      state.abortController.abort();
    }
  });

  el.newChatBtn.addEventListener("click", () => {
    clearChatCanvas();
  });

  el.hfSearchForm.addEventListener("submit", (evt) => {
    evt.preventDefault();
    runHfSearch();
  });
  el.hfPullCancelBtn.addEventListener("click", () => {
    if (state.hfPullAbortController) state.hfPullAbortController.abort();
  });
  el.hfNewChatBtn.addEventListener("click", () => {
    if (state.hfAbortController) state.hfAbortController.abort();
    state.hfMessages = [];
    el.hfChatMessages.innerHTML = "";
  });
  el.hfStopBtn.addEventListener("click", () => {
    if (state.hfAbortController) state.hfAbortController.abort();
  });
  el.hfChatForm.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const txt = el.hfChatInput.value.trim();
    if (!txt || state.hfStreaming) return;
    el.hfChatInput.value = "";
    sendHfAdvisorMessage(txt);
  });
  el.hfChatInput.addEventListener("keydown", (evt) => {
    if (evt.key === "Enter" && !evt.shiftKey) {
      evt.preventDefault();
      el.hfChatForm.requestSubmit();
    }
  });
  document.querySelectorAll("[data-hf-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const prompt = btn.getAttribute("data-hf-prompt");
      if (prompt) sendHfAdvisorMessage(prompt);
    });
  });

  async function init() {
    await Promise.all([loadHealth(), loadSettings(), loadHardware(), loadOllamaInfo(), loadRunningModels(), loadProjects()]);
    await loadModels();
  }

  init();
})();
