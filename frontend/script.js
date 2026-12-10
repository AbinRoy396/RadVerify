(() => {
  const state = {
    page: "upload",
    scanFile: null,
    reportText: "",
    result: null,
    history: [],
    key: "",
    runtime: null,
    busy: false,

  };

  const NAV = [
    { key: "upload", label: "Dashboard", icon: "dashboard", sub: "Clinical input and processing" },
    { key: "analysis", label: "Analysis Workspace", icon: "biotech", sub: "AI findings and report comparison" },
    { key: "discrepancy", label: "Discrepancy Resolution", icon: "rule_settings", sub: "Resolve mismatches and omissions" },
    { key: "export", label: "Final Export", icon: "picture_as_pdf", sub: "Finalize and archive output" },
    { key: "history", label: "History & Archive", icon: "history", sub: "Compliance-grade retrieval" },
    { key: "help", label: "Help Center", icon: "help_center", sub: "Docs and guidance" },
  ];

  const $ = (id) => document.getElementById(id);
  const ICONS = {
    add: "+", analytics: "▥", biotech: "⌕", check_circle: "✓", close: "×",
    dashboard: "▦", fact_check: "✓", help_center: "?", history: "↶",
    insights: "▤", menu: "☰", monitoring: "◉", picture_as_pdf: "▤",
    receipt_long: "▤", rule_settings: "☷", science: "⚗", settings: "⚙",
    tune: "≡", workspace_premium: "★", emoji_events: "★",
  };

  function getSidebar() {
    return document.querySelector(".sidebar");
  }

  function isMobile() {
    return window.matchMedia("(max-width: 980px)").matches;
  }

  function ensureSidebarBackdrop() {
    let el = $("sidebarBackdrop");
    if (el) return el;

    el = document.createElement("div");
    el.id = "sidebarBackdrop";
    el.className = "backdrop";
    el.hidden = true;
    document.body.appendChild(el);
    return el;
  }

  function showSidebar(open) {
    const sb = getSidebar();
    if (!sb) return;

    sb.setAttribute("data-open", String(Boolean(open)));

    const bd = ensureSidebarBackdrop();
    if (isMobile()) {
      show(bd, Boolean(open));
    } else {
      show(bd, false);
    }
  }

  function esc(v) {
    return String(v ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function show(el, v) {
    if (!el) return;
    el.hidden = !v;
  }

  function openModal({ title, bodyHTML, footerHTML }) {
    $("modalTitle").textContent = title || "";
    $("modalBody").innerHTML = bodyHTML || "";
    $("modalFooter").innerHTML = footerHTML || "";

    // Modal overlay only (do not reuse for sidebar)
    showSidebar(false);
    show($("backdrop"), true);
    show($("modal"), true);
  }

  function closeModal() {
    show($("backdrop"), false);
    show($("modal"), false);
  }

  // Reusable UI components (HTML factories)
  function uiIcon(name) {
    return `<span class="material-symbols-outlined" aria-hidden="true">${ICONS[name] || "•"}</span>`;
  }

  function uiButton({ label, variant = "default", icon, id, disabled = false, extraClass = "" }) {
    const cls =
      variant === "primary"
        ? "btn btn--primary"
        : variant === "danger"
          ? "btn btn--danger"
          : variant === "ghost"
            ? "btn btn--ghost"
            : "btn";

    return `
      <button ${id ? `id="${esc(id)}"` : ""} class="${cls} ${extraClass}" type="button" ${disabled ? "disabled" : ""}>
        ${icon ? uiIcon(icon) : ""}
        ${esc(label)}
      </button>
    `;
  }

  function uiCard({ headerHTML = "", bodyHTML = "" }) {
    return `
      <div class="card">
        ${headerHTML ? `<div class="card__header">${headerHTML}</div>` : ""}
        <div class="card__body">${bodyHTML}</div>
      </div>
    `;
  }

  function uiBadge(status) {
    const s = String(status || "").toLowerCase();
    if (s === "verified") {
      return `<span class="badge badge--ok"><span class="badge__dot"></span>Verified</span>`;
    }
    if (s === "discrepancy") {
      return `<span class="badge badge--bad"><span class="badge__dot"></span>Discrepancy Found</span>`;
    }
    if (s === "processing") {
      return `<span class="badge badge--warn"><span class="badge__dot"></span>Processing</span>`;
    }
    return `<span class="badge"><span class="badge__dot"></span>${esc(status || "-")}</span>`;
  }

  function setStatusPill(kind) {
    const pill = $("statusPill");
    if (!pill) return;

    if (!kind) {
      pill.hidden = true;
      pill.className = "pill";
      pill.textContent = "";
      return;
    }

    pill.hidden = false;
    pill.className = "pill";

    if (kind === "bad") {
      pill.classList.add("pill--bad");
      pill.textContent = "Discrepancy";
      return;
    }
    if (kind === "warn") {
      pill.classList.add("pill--warn");
      pill.textContent = "Review Needed";
      return;
    }
    pill.classList.add("pill--ok");
    pill.textContent = "Match";
  }

  function renderNav() {
    const nav = $("nav");
    nav.innerHTML = NAV.map((n) => {
      const current = n.key === state.page;
      return `
        <button class="nav-item" id="nav-${esc(n.key)}" type="button" ${current ? 'aria-current="page"' : ""}>
          <span class="nav-item__icon">${uiIcon(n.icon)}</span>
          <span>${esc(n.label)}</span>
        </button>
      `;
    }).join("");

    NAV.forEach((n) => {
      const el = $("nav-" + n.key);
      el?.addEventListener("click", () => {
        if (["analysis", "discrepancy", "export"].includes(n.key) && !state.result) {
          openModal({
            title: "Analysis required",
            bodyHTML: `<p class="small">Run an analysis first from <b>Dashboard</b> to populate this screen.</p>`,
            footerHTML: uiButton({ label: "Got it", variant: "primary", id: "modalOk" }),
          });
          $("modalOk")?.addEventListener("click", closeModal);
          return;
        }
        setPage(n.key);
      });
    });
  }

  function setPage(pageKey) {
    state.page = pageKey;
    if (isMobile()) showSidebar(false);
    renderNav();

    const meta = NAV.find((n) => n.key === pageKey);
    $("pageTitle").textContent = meta?.label || "";
    $("pageSub").textContent = meta?.sub || "";

    if (pageKey === "upload") renderUpload();
    else if (pageKey === "analysis") renderAnalysis();
    else if (pageKey === "discrepancy") renderDiscrepancy();
    else if (pageKey === "export") renderExport();
    else if (pageKey === "history") renderHistory();
    else renderHelp();
  }

  const evidenceLabels = {
    verified: "Verified", discrepancy_detected: "Discrepancy detected",
    uncertain: "Uncertain", unverifiable: "Unverifiable",
  };

  async function request(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: { "X-API-Key": state.key },
      cache: "no-store",
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const messages = { 401: "Invalid local API key.", 403: "Invalid or missing local API key.",
        404: "This analysis is unavailable or has expired.", 503: "The local API is unavailable." };
      throw new Error(messages[response.status] || body.error?.message || body.detail?.message ||
        (response.status === 415 ? "Unsupported image or file signature." : `Request failed (${response.status}).`));
    }
    return response;
  }

  async function connect() {
    const runtime = await (await request("/runtime")).json();
    state.runtime = runtime;
    $("userRole").textContent = "Local Research Operator";
    $("backendStatus").textContent = runtime.checkpoint_ready
      ? `${runtime.active_model} / ${runtime.inference_device.toUpperCase()} / ready`
      : "Phase 3 checkpoint unavailable";
  }

  function present(id, data, report = "", retainedId = null) {
    const classification = data.research?.classification;
    const hc = data.research?.hc;
    const queue = Object.entries(data.verification_results?.measurement_comparisons || {}).map(([key, item]) => ({
      key, status: evidenceLabels[item.finding_status] || "Unverifiable",
      category: item.reason?.replaceAll("_", " ") || "Evidence unavailable",
      report: item.doctor_value,
    }));
    const findings = [{
      name: classification?.label?.replaceAll("_", " ") || "Phase 3 classification unavailable",
      confidence: classification?.confidence,
      rationale: classification?.status === "research_only"
        ? `Experimental Phase 3 classification / ${classification.device.toUpperCase()}`
        : (classification?.reason || "No experimental classification saved").replaceAll("_", " "),
    }, {
      name: "Experimental head circumference",
      rationale: hc?.estimate_mm != null
        ? `${hc.estimate_mm} mm, interval ${hc.interval_mm.map(value => value.toFixed(1)).join(" to ")} mm, research only`
        : "Unavailable: " + (hc?.reason || "No experimental measurement saved").replaceAll("_", " "),
    }, {
      name: "OOD gate unavailable",
      rationale: "Phase 3 has no compatible validated OOD gate.",
    }];
    state.result = {
      id, retainedId, study: "Fetal ultrasound research analysis", studyId: id || String(retainedId),
      timestamp: data.created_at || "", findings, queue,
      reportHTML: `<p style="white-space:pre-wrap">${esc(report || data.doctor_findings?.raw_text || "")}</p>`,
      discrepancyText: "Experimental evidence does not authorize definitive verification.",
      image: data.enhanced_png_base64,
      overlay: hc?.overlay_png_base64 || classification?.grad_cam_png_base64,
    };
  }

  async function runAnalysis() {
    if (state.busy) return;
    state.busy = true;
    const status = $("analysisMessage");
    const button = $("startBtn");
    const scan = state.scanFile;
    const report = state.reportText;
    button.disabled = true;
    status.textContent = "Checking local backend...";
    try {
      if (!state.key) throw new Error("Connect with the local API key first.");
      await connect();
      const form = new FormData();
      form.append("scan", scan);
      form.append("report", report);
      form.append("research_mode", String($("researchMode").checked));
      form.append("plane_reviewed", String($("planeReviewed").checked));
      const { job_id: id } = await (await request("/verify-async", { method: "POST", body: form })).json();
      for (;;) {
        const job = await (await request(`/verify-async/${encodeURIComponent(id)}`)).json();
        status.textContent = `Analysis ${job.status}`;
        if (job.status === "failed") throw new Error(job.error?.replaceAll("_", " ") || "Analysis failed.");
        if (job.status === "completed") {
          present(id, job.result, report, job.result.case_id);
          state.history.unshift({ id, retainedId: job.result.case_id, timestamp: job.result.created_at, type: "Ultrasound", status: "Completed" });
          setPage("analysis");
          return;
        }
        await new Promise(resolve => setTimeout(resolve, 1200));
      }
    } catch (error) {
      const detail = error instanceof TypeError ? "Local API unreachable. Start the backend and reload." : error.message;
      status.textContent = detail;
      if (!status.isConnected) $("backendStatus").textContent = detail;
    } finally {
      state.busy = false;
      button.disabled = false;
    }
  }

  async function openCase(row) {
    try {
      const path = row.id ? `/verify-async/${encodeURIComponent(row.id)}` : `/case/${row.retainedId}`;
      const response = await (await request(path)).json();
      present(row.id, row.id ? response.result : response, "", row.retainedId);
      setPage("analysis");
    } catch (error) {
      $("backendStatus").textContent = error.message;
    }
  }

  function renderUpload() {
    setStatusPill(null);

    const view = $("view");
    view.innerHTML = `
      <div style="max-width:720px;">
        <h1 class="h1 hero-title">Verify New Medical Scans</h1>
        <div class="hero-sub">Pair medical imagery with human-written reports for local research evidence comparison.</div>
      </div>

      <div class="grid grid--2" style="margin-top: 18px;">
        <div class="field">
          <div class="label">${uiIcon("image")} 1. Upload Medical Scans</div>
          <label class="dropzone" for="scanInput">
            <div class="dropzone__icon">${uiIcon("upload_file")}</div>
            <div class="dropzone__title">Drag & drop files here</div>
            <div class="dropzone__sub">Support for DICOM, JPEG, PNG and TIFF up to 20 MiB</div>
            <div class="dropzone__chips">
              <span class="chip">DICOM</span>
              <span class="chip">JPEG</span>
              <span class="chip">PNG</span>
              <span class="chip">TIFF</span>
            </div>
            <div id="scanName" class="small" style="margin-top: 12px;"></div>
          </label>
          <input id="scanInput" type="file" accept=".dcm,.dicom,.png,.jpg,.jpeg,.bmp,.tif,.tiff" hidden />
        </div>

        <div class="field">
          <div class="label">${uiIcon("subject")} 2. Human-Written Radiology Report</div>
          <label class="small">Upload report text <input id="reportFile" type="file" accept=".txt,text/plain"></label>
          <textarea id="reportInput" class="textarea" placeholder="Paste a de-identified radiology report. Do not include names, dates of birth, record numbers, or other identifying details."></textarea>
        </div>
      </div>

      <div class="small"><label><input id="researchMode" type="checkbox" checked> Experimental inference</label>
        <label><input id="planeReviewed" type="checkbox"> Head plane reviewed for research HC</label></div>
      <p id="analysisMessage" class="small" role="status">Research use only. Compatible Phase 3 OOD gate unavailable.</p>
      <div class="action-bar" style="margin-top: 16px;">
        <div class="action-bar__left">${uiIcon("info")}<p>Ensure all patient identifiers are redacted if required by local policy.</p></div>
        ${uiButton({ label: "Start Analysis", variant: "primary", icon: "bolt", id: "startBtn", disabled: true })}
      </div>

      <div style="margin-top: 20px; display:flex; align-items:center; justify-content:space-between; gap: 10px;">
        <div style="font-size: 18px; font-weight: 900;">Recent Activity</div>
        ${uiButton({ label: "View Full History", variant: "ghost", id: "goHistory" })}
      </div>

      ${uiCard({
        bodyHTML: `
          <div class="table-wrap">
            <table class="table" aria-label="Recent activity">
              <thead>
                <tr>
                  <th>Scan ID / Type</th>
                  <th>Scope</th>
                  <th>Timestamp</th>
                  <th>Verification Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                ${state.history
                  .slice(0, 3)
                  .map((r) => {
                    const action = r.status === "discrepancy" ? "Review" : r.status === "processing" ? "Waiting" : "Open";
                    return `
                      <tr>
                        <td>
                          <div style="display:flex; gap: 12px; align-items:center;">
                            <div style="width:40px; height:40px; border-radius: 12px; display:flex; align-items:center; justify-content:center; background:#f0f2f4; color: var(--primary);">${uiIcon(
                              "radiology"
                            )}</div>
                            <div>
                              <div style="font-weight: 900;">#${esc(r.id)}</div>
                              <div class="small">${esc(r.type)}</div>
                            </div>
                          </div>
                        </td>
                        <td style="font-weight:700;">Research</td>
                        <td style="color: var(--muted);">${esc(r.timestamp)}</td>
                        <td>${uiBadge(r.status)}</td>
                        <td>${uiButton({ label: action, variant: "ghost", id: `act-${esc(r.id)}` })}</td>
                      </tr>
                    `;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        `,
      })}
    `;

    const scanInput = $("scanInput");
    const reportInput = $("reportInput");
    const startBtn = $("startBtn");

    function syncStartEnabled() {
      state.reportText = reportInput.value;
      startBtn.disabled = state.busy || !(state.scanFile && state.reportText.trim());
    }

    function selectFile(file) {
      state.scanFile = file || null;
      $("scanName").textContent = file ? `Selected: ${file.name}` : "";
      syncStartEnabled();
    }
    scanInput.addEventListener("change", () => selectFile(scanInput.files?.[0]));
    const dropzone = scanInput.previousElementSibling;
    dropzone.addEventListener("dragover", event => event.preventDefault());
    dropzone.addEventListener("drop", event => {
      event.preventDefault();
      selectFile(event.dataTransfer.files[0]);
    });
    $("reportFile").addEventListener("change", async event => {
      const file = event.target.files[0];
      if (!file) return;
      if (file.size > 200000) {
        $("analysisMessage").textContent = "Report text file is too large.";
        return;
      }
      reportInput.value = await file.text();
      syncStartEnabled();
    });
    reportInput.value = state.reportText;
    reportInput.addEventListener("input", syncStartEnabled);
    $("scanName").textContent = state.scanFile ? `Selected: ${state.scanFile.name}` : "";
    syncStartEnabled();
    $("startBtn").addEventListener("click", runAnalysis);
    $("goHistory").addEventListener("click", () => setPage("history"));
    state.history.slice(0, 3).forEach(row => $("act-" + row.id)?.addEventListener("click", () => openCase(row)));
  }

  function renderAnalysis() {
    if (!state.result) {
      $("view").innerHTML = `<p class="small">No analysis yet. Go to Dashboard to submit a research case.</p>`;
      return;
    }

    const r = state.result;

    $("view").innerHTML = `
      <div class="workspace">
        <div class="workspace__bar">
          <div class="workspace__meta">
            <div class="workspace__title">${esc(r.study)}</div>
            <div class="workspace__sub">STUDY ID: ${esc(r.studyId)} · ${esc(r.timestamp)} · <span style="color: rgba(20, 143, 184, 1);">RESEARCH</span></div>
          </div>
          <div style="display:flex; gap: 10px; flex-wrap:wrap;">
            ${uiButton({ label: "Compare Previous", icon: "history", id: "comparePrev" })}
            ${uiButton({ label: "Review Evidence", variant: "primary", icon: "check_circle", id: "verifyStudy" })}
          </div>
        </div>

        <div class="workspace__body">
          <div class="viewer">
            <div class="viewer__tools">
              <button class="icon-btn" type="button" aria-label="Zoom">${uiIcon("zoom_in")}</button>
              <button class="icon-btn" type="button" aria-label="Pan">${uiIcon("pan_tool")}</button>
              <button class="icon-btn" type="button" aria-label="Brightness">${uiIcon("brightness_6")}</button>
              <button class="icon-btn" type="button" aria-label="Measure">${uiIcon("straighten")}</button>
              ${uiButton({ label: "AI Overlay", variant: "primary", icon: "visibility", id: "toggleOverlay", extraClass: "" })}
            </div>

            ${r.image ? `<img class="viewer__img" alt="Processed ultrasound scan" src="data:image/png;base64,${esc(r.image)}" />` : `<div class="viewer__img viewer__img--empty" role="img" aria-label="No scan uploaded">Upload a de-identified frame to preview it.</div>`}

            ${r.overlay ? `<img id="overlayBox" class="viewer__img" alt="Experimental image evidence" src="data:image/png;base64,${esc(r.overlay)}" hidden>` : ""}
          </div>

          <div class="findings">
            <div class="findings__header">
              <div class="findings__title">AI Findings</div>
              <div class="findings__ver">Research only</div>
            </div>
            <div class="findings__list">
              ${r.findings
                .map((f, idx) => {
                  const active = idx === 0;
                  const cls = active ? "finding-card finding-card--active" : "finding-card";
                  return `
                    <div class="${cls}">
                      <div class="finding-card__top">
                        <div class="finding-card__name">${esc(f.name)}</div>
                        <div class="finding-card__conf">${f.confidence == null ? "" : `${Math.round(f.confidence * 100)}% CONF.`}</div>
                      </div>
                      <div class="finding-card__text">${esc(f.rationale)}</div>
                    </div>
                  `;
                })
                .join("")}
            </div>
          </div>

          <div class="report">
            <div class="report__header">
              <div class="report__title">Human Authored Report</div>
              <div style="display:flex; gap: 6px;">
                <div style="width:10px; height:10px; border-radius:999px; background: var(--discrepancy);"></div>
                <div style="width:10px; height:10px; border-radius:999px; background: var(--omission);"></div>
              </div>
            </div>
            <div class="report__body">
              <div style="text-transform:uppercase; letter-spacing:0.18em; font-size: 12px; font-weight: 900; color: #9ca3af; margin-bottom: 10px;">Narrative Description</div>
              <div style="font-size: 18px; line-height: 1.7; color: #cbd5e1; display:flex; flex-direction:column; gap: 12px;">${r.reportHTML}</div>

              <div class="note">
                <div class="note__title">Discrepancy Detail</div>
                <div class="note__text">${esc(r.discrepancyText)}</div>
                <div class="note__actions">
                  ${uiButton({ label: "Override AI", variant: "danger", id: "overrideAI" })}
                  ${uiButton({ label: "Revise Report", variant: "primary", id: "reviseReport" })}
                </div>
              </div>
            </div>

            <div class="workspace__footer">
              <div class="footer-actions">
                <button class="icon-btn" type="button" aria-label="Chat">${uiIcon("chat_bubble")}</button>
                <button class="icon-btn" type="button" aria-label="Print">${uiIcon("print")}</button>
              </div>
              <div class="footer-actions">
                ${uiButton({ label: "Flag for Review", id: "flag" })}
                ${uiButton({ label: "Export Results", variant: "primary", id: "approve" })}
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    $("toggleOverlay").disabled = !r.overlay;
    $("toggleOverlay").addEventListener("click", () => {
      const overlay = $("overlayBox");
      overlay.hidden = !overlay.hidden;
    });
    for (const button of document.querySelectorAll(".viewer__tools .icon-btn, .workspace__footer .icon-btn")) {
      button.disabled = true;
      button.title = "Unavailable in the research workspace";
    }
    for (const id of ["overrideAI", "reviseReport", "flag"]) $(id).disabled = true;
    $("comparePrev").addEventListener("click", () => setPage("history"));
    $("verifyStudy").addEventListener("click", () => setPage("discrepancy"));
    $("approve").addEventListener("click", () => setPage("export"));
  }

  function renderDiscrepancy() {
    $("view").innerHTML = `<h1 class="h1">Verification Evidence</h1>${uiCard({bodyHTML:
      state.result ? `<div class="table-wrap"><table class="table"><thead><tr><th>Finding</th><th>Report (mm)</th><th>Status</th><th>Reason</th></tr></thead>
      <tbody>${state.result.queue.map(row => `<tr><td>${esc(row.key)}</td><td>${esc(row.report ?? "Unavailable")}</td>
      <td>${esc(row.status)}</td><td>${esc(row.category)}</td></tr>`).join("")}</tbody></table></div>` :
      '<p class="small">No analysis yet.</p>'})}`;
  }

  function renderExport() {
    $("view").innerHTML = `<h1 class="h1">Final Export</h1>${uiCard({bodyHTML:
      `<p class="small">Local research exports omit the raw input report and image by default.</p>
      ${uiButton({label:"Download JSON", id:"downloadJson", disabled:!state.result?.id})}
      ${uiButton({label:"Download PDF", id:"downloadPdf", disabled:!state.result?.id, variant:"primary"})}
      <p class="small" id="exportMessage" role="status"></p>`})}`;
    for (const kind of ["Json", "Pdf"]) {
      $("download" + kind).addEventListener("click", async () => {
        try {
          const response = await request(`/verify-async/${encodeURIComponent(state.result.id)}/export/${kind.toLowerCase()}`);
          const url = URL.createObjectURL(await response.blob());
          const link = document.createElement("a");
          link.href = url;
          link.download = "radverify." + kind.toLowerCase();
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) {
          $("exportMessage").textContent = error.message;
        }
      });
    }
  }

  async function renderHistory() {
    $("view").innerHTML = '<h1 class="h1">History &amp; Archive</h1><p class="small" id="historyMessage" role="status">Loading local history...</p><div id="historyList"></div>';
    const message = $("historyMessage");
    let retained = [];
    try {
      if (state.key) retained = await (await request("/history")).json();
      message.textContent = state.key ? "Session analyses and locally retained cases" : "Connect with the local API key.";
    } catch (error) {
      message.textContent = error.message;
    }
    if (!message.isConnected) return;
    const rows = [...state.history, ...retained.filter(row => !state.history.some(session => session.retainedId === row.id))
      .map(row => ({ retainedId: row.id, timestamp: row.created_at }))];
    $("historyList").innerHTML = uiCard({bodyHTML:`<div class="table-wrap"><table class="table"><thead><tr><th>Case</th><th>Timestamp</th><th>Actions</th></tr></thead>
      <tbody>${rows.map((row, index) => `<tr><td>${esc(row.id || row.retainedId)}</td><td>${esc(row.timestamp)}</td>
      <td>${uiButton({label:"Open", id:`openCase-${index}`})} ${uiButton({label:"Delete", id:`deleteCase-${index}`})}</td></tr>`).join("")}</tbody></table></div>
      ${rows.length ? "" : '<p class="small">No analyses available.</p>'}`});
    rows.forEach((row, index) => {
      $("openCase-" + index).addEventListener("click", () => openCase(row));
      $("deleteCase-" + index).addEventListener("click", async () => {
        if (!window.confirm("Delete this local analysis?")) return;
        try {
          if (row.retainedId != null) await request(`/case/${row.retainedId}`, {method:"DELETE"});
          if (row.id) await request(`/verify-async/${encodeURIComponent(row.id)}`, {method:"DELETE"});
          state.history = state.history.filter(entry => entry !== row);
          if (state.result && ((row.id && state.result.id === row.id) ||
              (row.retainedId != null && state.result.retainedId === row.retainedId))) state.result = null;
          if (state.page === "history") renderHistory();
        } catch (error) {
          message.textContent = error.message;
        }
      });
    });
  }

  function renderHelp() {
    $("view").innerHTML = `
      <div style="text-align:center; padding: 26px; border-radius: 18px; background: linear-gradient(135deg, ${
        "rgba(31,102,173,1)"
      }, rgba(26,67,110,1)); color: white; box-shadow: var(--shadow);">
        <h1 class="h1" style="font-size: 30px;">How can we help you today?</h1>
        <div class="small" style="color: rgba(255,255,255,0.85); margin-top: 10px;">Local research image and report analysis.</div>
        <div style="max-width: 720px; margin: 18px auto 0 auto;">
          <span>Connect with your local API key to begin.</span>
        </div>
      </div>

      <div class="grid" style="grid-template-columns: 1fr; margin-top: 18px;">
        ${uiCard({
          bodyHTML: `
            <div style="display:flex; flex-direction:column; gap: 10px;">
              <div style="font-weight: 1000;">Quick Start</div>
              <div class="small">1) Open <b>Dashboard</b> and upload a de-identified ultrasound frame and enter or upload a report.</div>
              <div class="small">2) Click <b>Start Analysis</b> to see the Analysis Workspace.</div>
              <div class="small">3) Navigate to <b>Discrepancy Resolution</b> and then <b>Final Export</b>.</div>
            </div>
          `,
        })}
      </div>
    `;
  }

  function bindGlobal() {
    $("modalClose").addEventListener("click", closeModal);
    $("backdrop").addEventListener("click", closeModal);
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeModal();
    });

    // Sidebar (mobile)
    $("sidebarToggle")?.addEventListener("click", () => {
      const sb = getSidebar();
      const open = sb?.getAttribute("data-open") === "true";
      showSidebar(!open);
    });

    ensureSidebarBackdrop().addEventListener("click", () => showSidebar(false));
    window.addEventListener("resize", () => {
      if (!isMobile()) showSidebar(false);
    });

    $("newAnalysisBtn").addEventListener("click", () => {
      state.scanFile = null;
      state.reportText = "";
      state.result = null;
      setStatusPill(null);
      setPage("upload");
    });

    $("openSignIn").addEventListener("click", () => {
      openModal({
        title: "Connect to Local API",
        bodyHTML: '<label class="small" for="localKey">Local API key</label><input type="password" id="localKey" class="input" autocomplete="off"><p id="loginMessage" class="small" role="status"></p>',
        footerHTML: uiButton({label:"Connect", id:"loginOk", variant:"primary"}),
      });
      $("loginOk").addEventListener("click", async () => {
        const status = $("loginMessage");
        state.key = $("localKey").value.trim();
        try {
          await connect();
          closeModal();
          if (state.page === "history") renderHistory();
        } catch (error) {
          state.key = "";
          state.runtime = null;
          status.textContent = error instanceof TypeError ? "Local API unreachable." : error.message;
        }
      });
    });
  }

  function init() {
    bindGlobal();
    renderNav();
    setStatusPill(null);
    setPage("upload");
    fetch("/health", {cache:"no-store"}).then(response => {
      $("backendStatus").textContent = response.ok ? "Local API online - connect with key" : "Local API unavailable";
    }).catch(() => { $("backendStatus").textContent = "Local API unavailable"; });
  }

  init();
})();
