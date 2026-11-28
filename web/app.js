/**
 * TruthLens AI - Vercel Frontend Client
 * =====================================
 * Handles API communication with Render backend, reactive state management,
 * multimodal claim extraction, real-time agent progression, and dossier rendering.
 */

// Default Render Backend URL (Falls back to localhost if running locally)
const DEFAULT_API_URL = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
  ? "http://localhost:8000"
  : "https://truthlens-backend-api.onrender.com";

let currentApiUrl = localStorage.getItem("truthlens_api_url") || DEFAULT_API_URL;
let currentMode = "TEXT";
let selectedImageFile = null;
let currentDossierReport = null;

// DOM Elements
const statusBadge = document.getElementById("backend-status-badge");
const statusText = document.getElementById("backend-status-text");
const settingsModal = document.getElementById("settings-modal");
const openSettingsBtn = document.getElementById("open-settings-btn");
const closeSettingsBtn = document.getElementById("close-settings-btn");
const apiUrlInput = document.getElementById("api-url-input");
const testConnectionBtn = document.getElementById("test-connection-btn");
const saveSettingsBtn = document.getElementById("save-settings-btn");
const modalTestResult = document.getElementById("modal-test-result");

// Input Mode Tabs & Panels
const modeTabs = document.querySelectorAll(".mode-tab");
const panelText = document.getElementById("panel-TEXT");
const panelUrl = document.getElementById("panel-URL");
const panelImage = document.getElementById("panel-IMAGE");
const claimTextInput = document.getElementById("claim-text-input");
const articleUrlInput = document.getElementById("article-url-input");
const extractUrlBtn = document.getElementById("extract-url-btn");
const imageFileInput = document.getElementById("image-file-input");
const fileDropzone = document.getElementById("file-dropzone");
const dropzoneLabel = document.getElementById("dropzone-label");
const extractImageBtn = document.getElementById("extract-image-btn");

// Actions & Progress
const investigateBtn = document.getElementById("investigate-btn");
const samplePills = document.querySelectorAll(".pill-btn");
const agentsSection = document.getElementById("agents-section");
const pipelineStatus = document.getElementById("pipeline-status");
const errorBanner = document.getElementById("error-banner");
const errorMessage = document.getElementById("error-message");

// Dossier Output Elements
const dossierSection = document.getElementById("dossier-section");
const verdictBadge = document.getElementById("verdict-badge");
const confidenceVal = document.getElementById("confidence-val");
const dossierClaimText = document.getElementById("dossier-claim-text");
const dossierTimestamp = document.getElementById("dossier-timestamp");
const executiveSummaryText = document.getElementById("executive-summary-text");
const scoreReliability = document.getElementById("score-reliability");
const barReliability = document.getElementById("bar-reliability");
const scoreRelevance = document.getElementById("score-relevance");
const barRelevance = document.getElementById("bar-relevance");
const scoreAgreement = document.getElementById("score-agreement");
const barAgreement = document.getElementById("bar-agreement");
const scoreQuantity = document.getElementById("score-quantity");
const barQuantity = document.getElementById("bar-quantity");
const confidenceExplanation = document.getElementById("confidence-explanation");
const subclaimsContainer = document.getElementById("subclaims-container");
const supportingEvidenceList = document.getElementById("supporting-evidence-list");
const opposingEvidenceList = document.getElementById("opposing-evidence-list");
const citationsList = document.getElementById("citations-list");
const downloadMdBtn = document.getElementById("download-md-btn");
const downloadJsonBtn = document.getElementById("download-json-btn");

// -----------------------------------------------------------------------------
// 1. Backend Connectivity & Health Check
// -----------------------------------------------------------------------------

async function checkBackendHealth(targetUrl = currentApiUrl) {
  statusBadge.className = "status-badge connecting";
  statusText.textContent = "Connecting to Render...";

  try {
    const cleanUrl = targetUrl.replace(/\/+$/, "");
    const res = await fetch(`${cleanUrl}/api/status`, {
      method: "GET",
      headers: { "Accept": "application/json" }
    });

    if (res.ok) {
      const data = await res.json();
      statusBadge.className = "status-badge connected";
      statusText.textContent = data.gemini_connected ? "Render API: Connected" : "Render API: Connected (No Gemini Key)";
      return true;
    } else {
      throw new Error(`Server returned HTTP ${res.status}`);
    }
  } catch (err) {
    statusBadge.className = "status-badge error";
    statusText.textContent = "Render API: Offline";
    return false;
  }
}

// Settings Modal Handlers
openSettingsBtn.addEventListener("click", () => {
  apiUrlInput.value = currentApiUrl;
  modalTestResult.className = "test-result hidden";
  settingsModal.classList.remove("hidden");
});

closeSettingsBtn.addEventListener("click", () => {
  settingsModal.classList.add("hidden");
});

testConnectionBtn.addEventListener("click", async () => {
  const testUrl = apiUrlInput.value.trim().replace(/\/+$/, "");
  modalTestResult.className = "test-result";
  modalTestResult.textContent = "Testing connection...";
  modalTestResult.classList.remove("hidden");

  try {
    const res = await fetch(`${testUrl}/health`, { method: "GET" });
    if (res.ok) {
      modalTestResult.className = "test-result success";
      modalTestResult.textContent = "✓ Success! Backend API is healthy and reachable.";
    } else {
      throw new Error(`Status ${res.status}`);
    }
  } catch (e) {
    modalTestResult.className = "test-result error";
    modalTestResult.textContent = `✗ Connection failed: ${e.message}. If using Render free tier, allow 45s for cold start.`;
  }
});

saveSettingsBtn.addEventListener("click", async () => {
  const newUrl = apiUrlInput.value.trim().replace(/\/+$/, "");
  if (newUrl) {
    currentApiUrl = newUrl;
    localStorage.setItem("truthlens_api_url", newUrl);
    settingsModal.classList.add("hidden");
    await checkBackendHealth();
  }
});

// -----------------------------------------------------------------------------
// 2. Input Mode Switching
// -----------------------------------------------------------------------------

modeTabs.forEach(tab => {
  tab.addEventListener("click", () => {
    modeTabs.forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    currentMode = tab.dataset.mode;

    panelText.classList.toggle("active", currentMode === "TEXT");
    panelUrl.classList.toggle("active", currentMode === "URL");
    panelImage.classList.toggle("active", currentMode === "IMAGE");
  });
});

// Quick Sample Pills
samplePills.forEach(pill => {
  pill.addEventListener("click", () => {
    claimTextInput.value = pill.dataset.query;
    // Switch to TEXT tab
    modeTabs[0].click();
    claimTextInput.focus();
  });
});

// -----------------------------------------------------------------------------
// 3. Multimodal Extraction Handlers (URL & Image)
// -----------------------------------------------------------------------------

// URL Claim Extraction
extractUrlBtn.addEventListener("click", async () => {
  const url = articleUrlInput.value.trim();
  if (!url) {
    showError("Please enter a valid webpage URL.");
    return;
  }

  extractUrlBtn.disabled = true;
  extractUrlBtn.innerHTML = "<span>Scraping & Extracting...</span>";
  hideError();

  try {
    const res = await fetch(`${currentApiUrl}/api/extract-url`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url })
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Failed to extract claim from URL");
    }

    const data = await res.json();
    claimTextInput.value = data.claim;
    modeTabs[0].click(); // Switch to text input to let user review
    claimTextInput.focus();
  } catch (err) {
    showError(err.message);
  } finally {
    extractUrlBtn.disabled = false;
    extractUrlBtn.innerHTML = "<span>Extract Claim</span>";
  }
});

// Image File Selection & Dropzone
imageFileInput.addEventListener("change", (e) => {
  if (e.target.files && e.target.files[0]) {
    handleSelectedImage(e.target.files[0]);
  }
});

fileDropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  fileDropzone.classList.add("dragover");
});

fileDropzone.addEventListener("dragleave", () => {
  fileDropzone.classList.remove("dragover");
});

fileDropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  fileDropzone.classList.remove("dragover");
  if (e.dataTransfer.files && e.dataTransfer.files[0]) {
    handleSelectedImage(e.dataTransfer.files[0]);
  }
});

function handleSelectedImage(file) {
  selectedImageFile = file;
  dropzoneLabel.textContent = `Selected: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
  extractImageBtn.classList.remove("hidden");
}

extractImageBtn.addEventListener("click", async () => {
  if (!selectedImageFile) return;

  extractImageBtn.disabled = true;
  extractImageBtn.innerHTML = "<span>Analyzing Image with Gemini Vision...</span>";
  hideError();

  const formData = new FormData();
  formData.append("file", selectedImageFile);

  try {
    const res = await fetch(`${currentApiUrl}/api/extract-image`, {
      method: "POST",
      body: formData
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Failed to analyze image");
    }

    const data = await res.json();
    claimTextInput.value = data.claim;
    modeTabs[0].click();
    claimTextInput.focus();
  } catch (err) {
    showError(err.message);
  } finally {
    extractImageBtn.disabled = false;
    extractImageBtn.innerHTML = "<span>Extract Claim via Gemini Vision</span>";
  }
});

// -----------------------------------------------------------------------------
// 4. Investigation Pipeline Execution
// -----------------------------------------------------------------------------

investigateBtn.addEventListener("click", async () => {
  const claim = claimTextInput.value.trim();
  if (!claim) {
    showError("Please enter a factual statement or research claim to verify.");
    claimTextInput.focus();
    return;
  }

  if (claim.length < 10) {
    showError("Query is too short. Please provide at least 10 characters for substantive research.");
    return;
  }

  hideError();
  dossierSection.classList.add("hidden");
  agentsSection.classList.remove("hidden");
  investigateBtn.disabled = true;
  investigateBtn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="spin"><circle cx="12" cy="12" r="10"></circle><path d="M12 2a10 10 0 0 1 10 10"></path></svg><span>Cognitive Pipeline Investigating...</span>`;

  // Animate pipeline agents through realistic steps
  resetAgentCards();
  setAgentState("agent-research", "running", "Deconstructing statement into atomic sub-claims & search queries...");
  pipelineStatus.textContent = "Research Agent: Planning & decomposing...";

  const agentSequenceTimer1 = setTimeout(() => {
    setAgentState("agent-research", "completed", "Subclaims decomposed");
    setAgentState("agent-evidence", "running", "Harvesting live web evidence & evaluating source authority...");
    pipelineStatus.textContent = "Evidence Agent: Harvesting web citations...";
  }, 3500);

  const agentSequenceTimer2 = setTimeout(() => {
    setAgentState("agent-evidence", "completed", "Evidence harvested & tagged");
    setAgentState("agent-verification", "running", "Forensically cross-examining claims and computing confidence...");
    pipelineStatus.textContent = "Verification Agent: Cross-checking evidence...";
  }, 7500);

  const agentSequenceTimer3 = setTimeout(() => {
    setAgentState("agent-verification", "completed", "Cross-examination complete");
    setAgentState("agent-report", "running", "Synthesizing comprehensive fact-checking dossier...");
    pipelineStatus.textContent = "Report Agent: Synthesizing final dossier...";
  }, 11500);

  try {
    const res = await fetch(`${currentApiUrl}/api/investigate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        claim: claim,
        origin_type: currentMode,
        origin_detail: currentMode === "URL" ? articleUrlInput.value.trim() : null
      })
    });

    clearTimeout(agentSequenceTimer1);
    clearTimeout(agentSequenceTimer2);
    clearTimeout(agentSequenceTimer3);

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || `Server error (HTTP ${res.status})`);
    }

    const report = await res.json();
    currentDossierReport = report;

    // Mark all agents completed
    setAgentState("agent-research", "completed");
    setAgentState("agent-evidence", "completed");
    setAgentState("agent-verification", "completed");
    setAgentState("agent-report", "completed");
    pipelineStatus.textContent = "Investigation Complete";

    renderDossier(report);
  } catch (err) {
    clearTimeout(agentSequenceTimer1);
    clearTimeout(agentSequenceTimer2);
    clearTimeout(agentSequenceTimer3);
    setAgentState("agent-report", "failed");
    pipelineStatus.textContent = "Investigation Failed";
    showError(err.message);
  } finally {
    investigateBtn.disabled = false;
    investigateBtn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg><span>Initiate Deep Investigation</span>`;
  }
});

function resetAgentCards() {
  ["agent-research", "agent-evidence", "agent-verification", "agent-report"].forEach(id => {
    setAgentState(id, "pending");
  });
}

function setAgentState(agentId, state, desc = null) {
  const card = document.getElementById(agentId);
  if (!card) return;
  card.className = `agent-card ${state}`;
  const pill = card.querySelector(".agent-state-pill");
  pill.className = `agent-state-pill ${state}`;
  pill.textContent = state.charAt(0).toUpperCase() + state.slice(1);
  if (desc) {
    const descEl = card.querySelector(".agent-desc");
    if (descEl) descEl.textContent = desc;
  }
}

// -----------------------------------------------------------------------------
// 5. Dossier Rendering
// -----------------------------------------------------------------------------

function renderDossier(report) {
  dossierSection.classList.remove("hidden");

  // Verdict Styling
  const v = (report.verdict || "UNVERIFIED").toUpperCase();
  verdictBadge.textContent = report.verdict;
  if (v.includes("TRUE") && !v.includes("HALF") && !v.includes("MIXED")) {
    verdictBadge.className = "verdict-badge true";
  } else if (v.includes("FALSE") || v.includes("MISLEADING") || v.includes("DEBUNKED")) {
    verdictBadge.className = "verdict-badge false";
  } else if (v.includes("MIXED") || v.includes("HALF")) {
    verdictBadge.className = "verdict-badge mixed";
  } else {
    verdictBadge.className = "verdict-badge unverified";
  }

  // Confidence Score
  const scorePct = Math.round((report.confidence_score || 0) * 100);
  confidenceVal.textContent = `${scorePct}%`;
  dossierClaimText.textContent = report.claim;
  dossierTimestamp.textContent = new Date().toUTCString();

  // Executive Summary
  executiveSummaryText.textContent = report.executive_summary || "No executive summary generated.";

  // Confidence Breakdown
  const ca = report.confidence_assessment;
  if (ca) {
    const rel = Math.round((ca.source_reliability_score || 0.7) * 100);
    const rev = Math.round((ca.source_relevance_score || 0.8) * 100);
    const agr = Math.round((ca.consensus_agreement_score || 0.7) * 100);
    const qty = Math.round((ca.evidence_quantity_score || 0.7) * 100);

    scoreReliability.textContent = `${rel}%`;
    barReliability.style.width = `${rel}%`;
    scoreRelevance.textContent = `${rev}%`;
    barRelevance.style.width = `${rev}%`;
    scoreAgreement.textContent = `${agr}%`;
    barAgreement.style.width = `${agr}%`;
    scoreQuantity.textContent = `${qty}%`;
    barQuantity.style.width = `${qty}%`;

    confidenceExplanation.textContent = ca.score_explanation || ca.limitations || "";
  }

  // Subclaims
  subclaimsContainer.innerHTML = "";
  if (report.verifications && report.verifications.length > 0) {
    report.verifications.forEach(item => {
      const card = document.createElement("div");
      card.className = "subclaim-card";
      const stanceClass = (item.stance || "MIXED").toLowerCase();
      card.innerHTML = `
        <div class="subclaim-top">
          <span class="subclaim-id">${item.subclaim_id}</span>
          <span class="subclaim-stance ${stanceClass}">${item.stance}</span>
        </div>
        <p class="subclaim-statement">${escapeHtml(item.subclaim_statement)}</p>
        <p class="subclaim-reasoning">${escapeHtml(item.reasoning)}</p>
      `;
      subclaimsContainer.appendChild(card);
    });
  } else {
    subclaimsContainer.innerHTML = "<p class='tab-panel-note'>No subclaims deconstructed.</p>";
  }

  // Segregated Evidence
  supportingEvidenceList.innerHTML = "";
  opposingEvidenceList.innerHTML = "";

  const sources = report.evidence_sources || [];
  const supporting = sources.filter(s => s.stance_tag === "SUPPORTING");
  const opposing = sources.filter(s => s.stance_tag === "OPPOSING" || s.stance_tag === "CONTEXT");

  if (supporting.length > 0) {
    supporting.forEach(item => supportingEvidenceList.appendChild(createEvidenceCard(item)));
  } else {
    supportingEvidenceList.innerHTML = "<p class='tab-panel-note'>No directly supporting evidence retrieved.</p>";
  }

  if (opposing.length > 0) {
    opposing.forEach(item => opposingEvidenceList.appendChild(createEvidenceCard(item)));
  } else {
    opposingEvidenceList.innerHTML = "<p class='tab-panel-note'>No contradicting or opposing evidence retrieved.</p>";
  }

  // Citations List
  citationsList.innerHTML = "";
  if (report.references && report.references.length > 0) {
    report.references.forEach(ref => {
      const li = document.createElement("li");
      li.innerHTML = `<a href="${ref}" target="_blank" rel="noopener noreferrer">${escapeHtml(ref)} ↗</a>`;
      citationsList.appendChild(li);
    });
  } else {
    citationsList.innerHTML = "<li>No citations available.</li>";
  }

  // Scroll smoothly to dossier
  dossierSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

function createEvidenceCard(item) {
  const el = document.createElement("div");
  el.className = "evidence-item-card";
  const trustedBadge = item.is_trusted_domain ? `<span class="trusted-badge">Verified Domain</span>` : "";
  el.innerHTML = `
    <div class="evidence-domain-row">
      <span class="domain-name">${escapeHtml(item.domain || "Web Source")}</span>
      ${trustedBadge}
    </div>
    <p class="evidence-snippet">"${escapeHtml(item.snippet || item.title)}"</p>
    <a href="${item.url}" target="_blank" rel="noopener noreferrer" class="evidence-link">
      <span>${escapeHtml(item.title || "Inspect Primary Source")}</span>
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>
    </a>
  `;
  return el;
}

// -----------------------------------------------------------------------------
// 6. Report Export Functions (Markdown & JSON)
// -----------------------------------------------------------------------------

downloadMdBtn.addEventListener("click", () => {
  if (!currentDossierReport) return;
  const r = currentDossierReport;
  let md = `# TruthLens AI — Fact-Checking Dossier\n\n`;
  md += `**Claim:** ${r.claim}\n`;
  md += `**Verdict:** ${r.verdict}\n`;
  md += `**Confidence Score:** ${Math.round(r.confidence_score * 100)}%\n`;
  md += `**Date:** ${new Date().toISOString()}\n\n`;
  md += `## Executive Summary\n${r.executive_summary}\n\n`;
  md += `## Deconstructed Propositions\n`;
  (r.verifications || []).forEach(v => {
    md += `- **[${v.stance}]** ${v.subclaim_statement} (${Math.round(v.confidence_score * 100)}%)\n  *Reasoning:* ${v.reasoning}\n`;
  });
  md += `\n## Verified Citations\n`;
  (r.references || []).forEach(ref => {
    md += `- ${ref}\n`;
  });

  downloadBlob(md, `truthlens_dossier_${Date.now()}.md`, "text/markdown");
});

downloadJsonBtn.addEventListener("click", () => {
  if (!currentDossierReport) return;
  const jsonStr = JSON.stringify(currentDossierReport, null, 2);
  downloadBlob(jsonStr, `truthlens_dossier_${Date.now()}.json`, "application/json");
});

function downloadBlob(content, filename, contentType) {
  const blob = new Blob([content], { type: contentType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// -----------------------------------------------------------------------------
// 7. Utility Functions
// -----------------------------------------------------------------------------

function showError(msg) {
  errorMessage.textContent = msg;
  errorBanner.classList.remove("hidden");
  errorBanner.scrollIntoView({ behavior: "smooth", block: "center" });
}

function hideError() {
  errorBanner.classList.add("hidden");
}

function escapeHtml(text) {
  if (!text) return "";
  const map = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#039;'
  };
  return String(text).replace(/[&<>"']/g, m => map[m]);
}

// Initial health check on startup
checkBackendHealth();
