// RMS Slack-Native Integration Demo App Frontend JS

document.addEventListener("DOMContentLoaded", () => {
    // Current Active Candidate ID for Modal View
    let activeCandidateId = null;

    // --- Tab Controller ---
    const navButtons = document.querySelectorAll(".nav-btn");
    navButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            navButtons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            const targetTabId = btn.dataset.tab;
            document.querySelectorAll(".tab-pane").forEach(pane => {
                pane.classList.remove("active");
            });
            document.getElementById(targetTabId).classList.add("active");
        });
    });

    // --- API Calls & Data Fetching ---
    
    async function loadCandidates() {
        try {
            const res = await fetch("/api/candidates");
            if (!res.ok) throw new Error("Failed to load candidates");
            const candidates = await res.ok ? await res.json() : [];
            
            renderCandidatesTable(candidates);
            updateMetrics(candidates);
        } catch (err) {
            console.error(err);
            alert("Error loading candidates. Make sure server is running.");
        }
    }

    async function loadSettings() {
        try {
            const res = await fetch("/api/settings");
            if (!res.ok) throw new Error("Failed to load settings");
            const settings = await res.json();
            
            // Populate Config Tab
            document.getElementById("set-slack-channel").value = settings.slack_channel || "";
            
            // Update bot status metrics
            const statusEl = document.getElementById("metric-bot-status");
            if (settings.slack_configured) {
                statusEl.textContent = "Socket Mode Listening";
                statusEl.className = "text-success";
            } else {
                statusEl.textContent = "Sandbox Mode";
                statusEl.className = "text-warning";
            }
        } catch (err) {
            console.error("Error loading settings:", err);
        }
    }

    function renderCandidatesTable(candidates) {
        const tbody = document.getElementById("candidates-table-body");
        tbody.innerHTML = "";

        if (candidates.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" class="text-center">No candidates found. Use the Sandbox tab to upload a mock CV!</td></tr>`;
            return;
        }

        candidates.forEach(cand => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td class="candidate-name-cell">${cand.name}</td>
                <td>${cand.email || "N/A"}</td>
                <td class="text-center"><span class="score-badge">${cand.fit_score}%</span></td>
                <td><span class="status-label status-${cand.status.toLowerCase()}">${cand.status}</span></td>
                <td>${formatDate(cand.screening_date)}</td>
                <td class="text-right">
                    <button class="btn btn-secondary btn-view" data-id="${cand.id}">🔍 Details</button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        // Attach event listeners to Details buttons
        document.querySelectorAll(".btn-view").forEach(btn => {
            btn.addEventListener("click", () => {
                const id = btn.dataset.id;
                openCandidateModal(id);
            });
        });
    }

    function updateMetrics(candidates) {
        document.getElementById("metric-total").textContent = candidates.length;
        document.getElementById("metric-shortlisted").textContent = candidates.filter(c => c.status === "Shortlisted").length;
        document.getElementById("metric-interviewing").textContent = candidates.filter(c => c.status === "Interviewing").length;
    }

    async function openCandidateModal(id) {
        activeCandidateId = id;
        try {
            const res = await fetch(`/api/candidates/${id}`);
            if (!res.ok) throw new Error("Failed to load candidate details");
            const data = await res.json();
            
            const cand = data.candidate;
            const feedbacks = data.feedbacks;

            // Fill Overview
            document.getElementById("mod-name").textContent = cand.name;
            document.getElementById("mod-avatar").textContent = cand.name.split(" ").map(n => n[0]).join("");
            document.getElementById("mod-contact").textContent = `Email: ${cand.email || "N/A"} | Phone: ${cand.phone || "N/A"}`;
            document.getElementById("mod-score").textContent = `${cand.fit_score}%`;
            document.getElementById("mod-summary").textContent = cand.raw_summary || "No AI summary parsed.";

            // Fit skill tags
            const matchedEl = document.getElementById("mod-skills-matched");
            const missingEl = document.getElementById("mod-skills-missing");
            matchedEl.innerHTML = "";
            missingEl.innerHTML = "";

            if (cand.matched_skills.length > 0) {
                cand.matched_skills.forEach(s => {
                    const span = document.createElement("span");
                    span.textContent = s;
                    matchedEl.appendChild(span);
                });
            } else {
                matchedEl.innerHTML = "<span>None</span>";
            }

            if (cand.missing_skills.length > 0) {
                cand.missing_skills.forEach(s => {
                    const span = document.createElement("span");
                    span.textContent = s;
                    missingEl.appendChild(span);
                });
            } else {
                missingEl.innerHTML = "<span>None</span>";
            }

            // Fill feedbacks timeline
            const timelineEl = document.getElementById("feedback-timeline");
            timelineEl.innerHTML = "";

            if (feedbacks.length === 0) {
                timelineEl.innerHTML = `<p class="subtitle text-center">No feedback logged yet. Direct Message the Slack bot to log feedback!</p>`;
            } else {
                feedbacks.forEach(f => {
                    const item = document.createElement("div");
                    item.className = `timeline-item verdict-${f.verdict}`;
                    item.innerHTML = `
                        <div class="t-header">
                            <span>${f.interviewer_name}</span>
                            <span class="${f.verdict === 'HIRE' ? 'text-success' : 'text-danger'}">${f.verdict} (${f.score}%)</span>
                        </div>
                        <p class="t-comments">"${f.comments}"</p>
                        <div class="t-meta">${formatDate(f.timestamp)} ${f.slack_user_id ? '| Slack ID: ' + f.slack_user_id : ''}</div>
                    `;
                    timelineEl.appendChild(item);
                });
            }

            // Display modal
            document.getElementById("detail-modal").style.display = "block";

        } catch (err) {
            console.error(err);
            alert("Error loading details");
        }
    }

    // Modal close hooks
    document.getElementById("btn-close-modal").addEventListener("click", () => {
        document.getElementById("detail-modal").style.display = "none";
    });

    window.addEventListener("click", (e) => {
        const modal = document.getElementById("detail-modal");
        if (e.target === modal) {
            modal.style.display = "none";
        }
    });

    // --- Pipeline Status Control Buttons ---
    document.querySelectorAll(".status-btn").forEach(btn => {
        btn.addEventListener("click", async () => {
            if (!activeCandidateId) return;
            const status = btn.dataset.status;

            try {
                const res = await fetch(`/api/candidates/${activeCandidateId}/status`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ status })
                });

                if (res.ok) {
                    // Reload modal detail to show updated state
                    openCandidateModal(activeCandidateId);
                    loadCandidates();
                }
            } catch (err) {
                console.error("Failed to update status:", err);
            }
        });
    });

    // --- Forms Submissions ---

    // 1. Settings Submit
    document.getElementById("settings-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const gemini_key = document.getElementById("set-gemini-key").value.trim();
        const slack_bot_token = document.getElementById("set-slack-bot").value.trim();
        const slack_app_token = document.getElementById("set-slack-app").value.trim();
        const slack_channel = document.getElementById("set-slack-channel").value.trim();

        try {
            const res = await fetch("/api/settings", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ gemini_key, slack_bot_token, slack_app_token, slack_channel })
            });

            if (res.ok) {
                alert("Configuration saved & service reloaded successfully!");
                loadSettings();
            } else {
                alert("Failed to save settings.");
            }
        } catch (err) {
            console.error(err);
            alert("Error saving settings.");
        }
    });

    // 2. Manual Feedback Submit
    document.getElementById("feedback-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!activeCandidateId) return;

        const interviewer_name = document.getElementById("feed-interviewer").value.trim();
        const verdict = document.getElementById("feed-verdict").value;
        const score = parseInt(document.getElementById("feed-score").value);
        const comments = document.getElementById("feed-comments").value.trim();

        try {
            const res = await fetch(`/api/candidates/${activeCandidateId}/feedback`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ interviewer_name, verdict, score, comments })
            });

            if (res.ok) {
                // Clear form
                document.getElementById("feed-interviewer").value = "";
                document.getElementById("feed-score").value = "";
                document.getElementById("feed-comments").value = "";
                
                // Refresh Modal & Main Table
                openCandidateModal(activeCandidateId);
                loadCandidates();
            }
        } catch (err) {
            console.error(err);
            alert("Error saving feedback.");
        }
    });

    // --- Sandbox Simulations ---

    // 1. Simulate CV Upload
    document.getElementById("btn-sim-upload").addEventListener("click", async () => {
        const name = document.getElementById("sim-cv-name").value.trim();
        if (!name) {
            alert("Please input a candidate name.");
            return;
        }

        const btn = document.getElementById("btn-sim-upload");
        btn.disabled = true;
        btn.textContent = "Processing PDF scan...";

        try {
            const res = await fetch("/api/simulate/upload", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ name })
            });

            if (res.ok) {
                setTimeout(() => {
                    alert(`PDF upload simulated for ${name}. Parsing & Slack Alert triggered.`);
                    loadCandidates();
                    btn.disabled = false;
                    btn.textContent = "Simulate Folder PDF Drop";
                    document.getElementById("sim-cv-name").value = "";
                }, 2000);
            }
        } catch (err) {
            console.error(err);
            btn.disabled = false;
            btn.textContent = "Simulate Folder PDF Drop";
        }
    });

    // 2. Simulate Slack Message
    document.getElementById("btn-sim-slack").addEventListener("click", async () => {
        const text = document.getElementById("sim-slack-text").value.trim();
        if (!text) {
            alert("Please type a feedback text comment.");
            return;
        }

        const btn = document.getElementById("btn-sim-slack");
        btn.disabled = true;
        btn.textContent = "Slack Webhook Parsing...";

        try {
            const res = await fetch("/api/simulate/slack-feedback", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text })
            });

            if (res.ok) {
                setTimeout(() => {
                    alert("Slack chat feedback received & parsed! Candidate profile updated.");
                    loadCandidates();
                    if (activeCandidateId) openCandidateModal(activeCandidateId);
                    btn.disabled = false;
                    btn.textContent = "Simulate Slack Bot Webhook";
                    document.getElementById("sim-slack-text").value = "";
                }, 2500);
            }
        } catch (err) {
            console.error(err);
            btn.disabled = false;
            btn.textContent = "Simulate Slack Bot Webhook";
        }
    });

    // Refresh button
    document.getElementById("btn-refresh").addEventListener("click", () => {
        loadCandidates();
        loadSettings();
    });

    // --- Helper Utilities ---
    function formatDate(dateStr) {
        if (!dateStr) return "N/A";
        const date = new Date(dateStr);
        return date.toLocaleDateString("en-US", {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit"
        });
    }

    // Initial Load
    loadCandidates();
    loadSettings();
});
