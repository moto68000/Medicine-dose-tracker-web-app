/**
 * MediTracker - Client-side SPA Application Logic
 */

// --- Global State ---
let authToken = localStorage.getItem("meditracker_token") || null;
let currentUser = null;
let medicines = [];

// --- API Helper ---
async function apiRequest(endpoint, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (authToken) {
        headers["Authorization"] = `Bearer ${authToken}`;
    }

    const response = await fetch(endpoint, { ...options, headers });
    if (response.status === 401) {
        logout();
        throw new Error("Session expired. Please log in again.");
    }
    if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || `Request failed with status ${response.status}`);
    }
    if (response.status === 204) return null;
    return await response.json();
}

// --- Theme Manager ---
function initTheme() {
    const savedTheme = localStorage.getItem("meditracker_theme") || "dark";
    document.body.setAttribute("data-theme", savedTheme);
    document.getElementById("themeToggle").textContent = savedTheme === "dark" ? "🌙" : "☀️";

    document.getElementById("themeToggle").addEventListener("click", () => {
        const cur = document.body.getAttribute("data-theme");
        const next = cur === "dark" ? "light" : "dark";
        document.body.setAttribute("data-theme", next);
        localStorage.setItem("meditracker_theme", next);
        document.getElementById("themeToggle").textContent = next === "dark" ? "🌙" : "☀️";
    });
}

// --- Auth State & UI Switching ---
function checkAuth() {
    if (authToken) {
        apiRequest("/api/auth/me")
            .then((user) => {
                currentUser = user;
                showAuthenticatedUI();
                loadDashboard();
            })
            .catch(() => {
                logout();
            });
    } else {
        showGuestUI();
    }
}

function showGuestUI() {
    document.getElementById("guestNav").classList.remove("hidden");
    document.getElementById("userNav").classList.add("hidden");
    document.getElementById("guestHero").classList.remove("hidden");
    document.getElementById("appDashboard").classList.add("hidden");
}

function showAuthenticatedUI() {
    document.getElementById("guestNav").classList.add("hidden");
    document.getElementById("userNav").classList.remove("hidden");
    document.getElementById("guestHero").classList.add("hidden");
    document.getElementById("appDashboard").classList.remove("hidden");
    document.getElementById("userGreeting").textContent = `Hi, ${currentUser.full_name.split(" ")[0]}`;
}

function logout() {
    authToken = null;
    currentUser = null;
    localStorage.removeItem("meditracker_token");
    showGuestUI();
}

// --- Dashboard & Medicines Loading ---
async function loadDashboard() {
    await Promise.all([
        loadMedicines(),
        loadAdherenceStats(),
        loadDoseLogs(),
        loadReminders(),
    ]);
}

async function loadMedicines() {
    try {
        medicines = await apiRequest("/api/medicines");
        renderMedicinesList();
    } catch (e) {
        console.error("Failed to load medicines:", e);
    }
}

function renderMedicinesList() {
    const grid = document.getElementById("medicinesGrid");
    if (medicines.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <span class="empty-icon">💊</span>
                <h3>No prescriptions tracked yet</h3>
                <p>Click "Add Medication" to track your first medicine dosage and frequency.</p>
            </div>
        `;
        return;
    }

    grid.innerHTML = medicines
        .map((med) => {
            const isLow = med.inventory_count <= med.low_inventory_alert;
            const stockPct = Math.min(Math.round((med.inventory_count / 30) * 100), 100);
            const times = (med.times_of_day || "08:00").split(",").map((t) => t.trim());

            return `
            <div class="medicine-card">
                <div>
                    <div class="card-top">
                        <span class="med-badge">${med.category}</span>
                        <div style="display:flex; gap:0.25rem;">
                            <button class="icon-btn" style="width:30px; height:30px; font-size:0.85rem;" title="Edit" onclick="openEditMedicineModal(${med.id})">✏️</button>
                            <button class="icon-btn" style="width:30px; height:30px; font-size:0.85rem; color:var(--danger);" title="Delete" onclick="deleteMedicine(${med.id})">🗑️</button>
                        </div>
                    </div>

                    <h3 class="med-name">${escapeHtml(med.name)}</h3>
                    <div class="med-dosage-text">💊 ${escapeHtml(med.dosage_amount)} ${escapeHtml(med.dosage_unit)}</div>

                    <div class="med-schedule-row">
                        <span>⏰ ${escapeHtml(med.frequency)}:</span>
                        ${times.map((t) => `<span class="time-chip">${t}</span>`).join("")}
                    </div>

                    ${
                        med.instructions
                            ? `<div class="med-instructions">📝 ${escapeHtml(med.instructions)}</div>`
                            : ""
                    }

                    <div class="med-stock-wrapper">
                        <div class="stock-info-row">
                            <span>Inventory Stock</span>
                            <span style="color:${isLow ? "var(--danger)" : "var(--emerald)"};">
                                ${med.inventory_count} ${escapeHtml(med.dosage_unit)} ${isLow ? "⚠️ (Low Stock)" : ""}
                            </span>
                        </div>
                        <div class="stock-bar-bg">
                            <div class="stock-bar-fill ${isLow ? "low" : ""}" style="width: ${stockPct}%;"></div>
                        </div>
                    </div>
                </div>

                <div class="card-actions">
                    <button class="btn btn-take-dose" onclick="takeMedicineDose(${med.id})">
                        ✅ Take Dose
                    </button>
                </div>
            </div>
        `;
        })
        .join("");
}

// --- Dose Adherence & Stats ---
async function loadAdherenceStats() {
    try {
        const stats = await apiRequest("/api/doses/adherence");
        document.getElementById("statActiveMeds").textContent = stats.total_active_medicines;
        document.getElementById("statDosesToday").textContent = stats.doses_taken_today;
        document.getElementById("statAdherence").textContent = `${stats.adherence_percentage}%`;
        document.getElementById("statLowStock").textContent = stats.low_inventory_warnings.length;
    } catch (e) {
        console.error(e);
    }
}

async function loadDoseLogs() {
    try {
        const logs = await apiRequest("/api/doses/logs");
        const tbody = document.getElementById("logsTableBody");
        if (logs.length === 0) {
            tbody.innerHTML = `<tr><td colspan="5" class="text-center text-muted">No dose logs recorded yet.</td></tr>`;
            return;
        }

        tbody.innerHTML = logs
            .map(
                (log) => `
            <tr>
                <td><strong>${escapeHtml(log.medicine_name || "Prescription")}</strong></td>
                <td>${escapeHtml(log.dosage_logged || "-")}</td>
                <td>${new Date(log.taken_at).toLocaleString()}</td>
                <td><span class="status-badge status-${log.status}">${log.status}</span></td>
                <td style="color:var(--text-secondary);">${escapeHtml(log.notes || "-")}</td>
            </tr>
        `
            )
            .join("");
    } catch (e) {
        console.error(e);
    }
}

// --- Take Dose Action ---
async function takeMedicineDose(medId) {
    try {
        await apiRequest(`/api/medicines/${medId}/take`, {
            method: "POST",
            body: JSON.stringify({ medicine_id: medId, notes: "Logged via dashboard" }),
        });
        loadDashboard();
    } catch (e) {
        alert(e.message);
    }
}

// --- Add / Edit Medicine Modal ---
function openAddMedicineModal() {
    document.getElementById("medModalTitle").textContent = "Add New Prescription";
    document.getElementById("medicineForm").reset();
    document.getElementById("medEditId").value = "";
    document.getElementById("medStockInput").value = "30";
    document.getElementById("medLowStockInput").value = "5";
    document.getElementById("medicineModal").classList.remove("hidden");
}

function openEditMedicineModal(id) {
    const med = medicines.find((m) => m.id === id);
    if (!med) return;

    document.getElementById("medModalTitle").textContent = `Edit ${med.name}`;
    document.getElementById("medEditId").value = med.id;
    document.getElementById("medNameInput").value = med.name;
    document.getElementById("medCategoryInput").value = med.category;
    document.getElementById("medDosageAmountInput").value = med.dosage_amount;
    document.getElementById("medDosageUnitInput").value = med.dosage_unit;
    document.getElementById("medFrequencyInput").value = med.frequency;
    document.getElementById("medTimesInput").value = med.times_of_day;
    document.getElementById("medStockInput").value = med.inventory_count;
    document.getElementById("medLowStockInput").value = med.low_inventory_alert;
    document.getElementById("medInstructionsInput").value = med.instructions || "";

    document.getElementById("medicineModal").classList.remove("hidden");
}

async function deleteMedicine(id) {
    if (!confirm("Are you sure you want to delete this prescription?")) return;
    try {
        await apiRequest(`/api/medicines/${id}`, { method: "DELETE" });
        loadDashboard();
    } catch (e) {
        alert(e.message);
    }
}

// --- Reminders & Notifications ---
async function loadReminders() {
    try {
        const notifs = await apiRequest("/api/reminders");
        const list = document.getElementById("notifList");
        const badge = document.getElementById("notifBadge");

        const unreadCount = notifs.filter((n) => !n.is_read).length;
        if (unreadCount > 0) {
            badge.classList.remove("hidden");
        } else {
            badge.classList.add("hidden");
        }

        if (notifs.length === 0) {
            list.innerHTML = `<div class="notif-item text-muted">No recent reminders.</div>`;
            return;
        }

        list.innerHTML = notifs
            .map(
                (n) => `
            <div class="notif-item" style="${n.is_read ? 'opacity:0.6;' : 'font-weight:700;'}">
                ${escapeHtml(n.message)}
                <div style="font-size:0.7rem; color:var(--text-muted); margin-top:2px;">
                    ${new Date(n.created_at).toLocaleTimeString()}
                </div>
            </div>
        `
            )
            .join("");
    } catch (e) {
        console.error(e);
    }
}

// --- Auth Modal & Handlers ---
function openAuthModal(mode = "login") {
    document.getElementById("authModal").classList.remove("hidden");
    if (mode === "login") {
        document.getElementById("loginSection").classList.remove("hidden");
        document.getElementById("registerSection").classList.add("hidden");
    } else {
        document.getElementById("loginSection").classList.add("hidden");
        document.getElementById("registerSection").classList.remove("hidden");
    }
}

function initAuthHandlers() {
    document.getElementById("openLoginBtn").addEventListener("click", () => openAuthModal("login"));
    document.getElementById("openRegisterBtn").addEventListener("click", () => openAuthModal("register"));
    document.getElementById("heroRegisterBtn").addEventListener("click", () => openAuthModal("register"));
    document.getElementById("closeAuthModalBtn").addEventListener("click", () => {
        document.getElementById("authModal").classList.add("hidden");
    });

    document.getElementById("switchToRegister").addEventListener("click", (e) => {
        e.preventDefault();
        openAuthModal("register");
    });

    document.getElementById("switchToLogin").addEventListener("click", (e) => {
        e.preventDefault();
        openAuthModal("login");
    });

    document.getElementById("logoutBtn").addEventListener("click", logout);

    // Login Form Submit
    document.getElementById("loginForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const email = document.getElementById("loginEmail").value;
        const password = document.getElementById("loginPassword").value;

        try {
            const data = await apiRequest("/api/auth/login", {
                method: "POST",
                body: JSON.stringify({ email, password }),
            });
            authToken = data.access_token;
            currentUser = data.user;
            localStorage.setItem("meditracker_token", authToken);
            document.getElementById("authModal").classList.add("hidden");
            showAuthenticatedUI();
            loadDashboard();
        } catch (err) {
            alert(err.message);
        }
    });

    // Register Form Submit
    document.getElementById("registerForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const full_name = document.getElementById("regFullName").value;
        const email = document.getElementById("regEmail").value;
        const password = document.getElementById("regPassword").value;

        try {
            const data = await apiRequest("/api/auth/register", {
                method: "POST",
                body: JSON.stringify({ full_name, email, password }),
            });
            authToken = data.access_token;
            currentUser = data.user;
            localStorage.setItem("meditracker_token", authToken);
            document.getElementById("authModal").classList.add("hidden");
            showAuthenticatedUI();
            loadDashboard();
        } catch (err) {
            alert(err.message);
        }
    });

    // Quick Demo Account Button
    document.getElementById("heroDemoLoginBtn").addEventListener("click", async () => {
        const demoEmail = `demo_${Math.floor(Math.random() * 10000)}@meditracker.com`;
        const demoPass = "demo12345";
        try {
            const data = await apiRequest("/api/auth/register", {
                method: "POST",
                body: JSON.stringify({ full_name: "Alex Demo Patient", email: demoEmail, password: demoPass }),
            });
            authToken = data.access_token;
            currentUser = data.user;
            localStorage.setItem("meditracker_token", authToken);
            showAuthenticatedUI();
            // Automatically seed demo prescriptions
            await apiRequest("/api/demo/seed", { method: "POST" });
            loadDashboard();
        } catch (err) {
            alert(err.message);
        }
    });
}

// --- Event Listeners Setup ---
function initEventListeners() {
    document.getElementById("openAddMedicineBtn").addEventListener("click", openAddMedicineModal);
    document.getElementById("closeMedModalBtn").addEventListener("click", () => {
        document.getElementById("medicineModal").classList.add("hidden");
    });
    document.getElementById("cancelMedModalBtn").addEventListener("click", () => {
        document.getElementById("medicineModal").classList.add("hidden");
    });

    // Medicine Form Save (Add or Update)
    document.getElementById("medicineForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const editId = document.getElementById("medEditId").value;
        const payload = {
            name: document.getElementById("medNameInput").value,
            category: document.getElementById("medCategoryInput").value,
            dosage_amount: document.getElementById("medDosageAmountInput").value,
            dosage_unit: document.getElementById("medDosageUnitInput").value,
            frequency: document.getElementById("medFrequencyInput").value,
            times_of_day: document.getElementById("medTimesInput").value,
            inventory_count: parseInt(document.getElementById("medStockInput").value) || 0,
            low_inventory_alert: parseInt(document.getElementById("medLowStockInput").value) || 5,
            instructions: document.getElementById("medInstructionsInput").value,
        };

        try {
            if (editId) {
                await apiRequest(`/api/medicines/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
            } else {
                await apiRequest("/api/medicines", { method: "POST", body: JSON.stringify(payload) });
            }
            document.getElementById("medicineModal").classList.add("hidden");
            loadDashboard();
        } catch (err) {
            alert(err.message);
        }
    });

    // Seed Demo Prescriptions
    document.getElementById("seedDemoBtn").addEventListener("click", async () => {
        try {
            await apiRequest("/api/demo/seed", { method: "POST" });
            loadDashboard();
        } catch (err) {
            alert(err.message);
        }
    });

    // Export CSV
    document.getElementById("exportCsvBtn").addEventListener("click", () => {
        window.open("/api/export/csv", "_blank");
    });

    document.getElementById("refreshLogsBtn").addEventListener("click", () => {
        loadDoseLogs();
        loadAdherenceStats();
    });

    // Notifications Toggle
    document.getElementById("notificationsBtn").addEventListener("click", (e) => {
        e.stopPropagation();
        document.getElementById("notifDropdown").classList.toggle("hidden");
    });
    document.addEventListener("click", () => {
        document.getElementById("notifDropdown").classList.add("hidden");
    });
}

function escapeHtml(str) {
    if (!str) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// --- DOM Ready ---
document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initAuthHandlers();
    initEventListeners();
    checkAuth();
});
