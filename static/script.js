const message = document.getElementById("message");

function showMessage(text, error = false) {
    message.textContent = text;
    message.style.color = error ? "#b91c1c" : "#15803d";
}

async function api(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: { "Content-Type": "application/json", ...options.headers }
    });

    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Request failed.");
    return data;
}

async function loadDashboard() {
    try {
        const data = await api("/api/dashboard");
        document.getElementById("totalReports").textContent = data.total_reports;
        document.getElementById("activeReports").textContent = data.active_reports;
        document.getElementById("availableTeams").textContent = data.available_teams;
        document.getElementById("population").textContent =
            data.population.total_population;

        const tbody = document.getElementById("reportsTable");
        tbody.replaceChildren();

        data.reports.forEach(report => {
            const row = document.createElement("tr");
            [report.id, report.disaster_type, report.location, report.severity,
             report.population, report.status].forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value ?? "";
                row.appendChild(cell);
            });

            const cell = document.createElement("td");
            const select = document.createElement("select");
            ["Pending", "In Progress", "Resolved"].forEach(status => {
                const option = document.createElement("option");
                option.value = status;
                option.textContent = status;
                select.appendChild(option);
            });
            select.value = report.status;
            select.addEventListener("change", async () => {
                try {
                    await api(`/api/reports/${encodeURIComponent(report.id)}/status`, {
                        method: "PATCH",
                        body: JSON.stringify({ status: select.value })
                    });
                    showMessage("Emergency status updated.");
                    await loadDashboard();
                } catch (error) {
                    showMessage(error.message, true);
                    await loadDashboard();
                }
            });
            cell.appendChild(select);
            row.appendChild(cell);
            tbody.appendChild(row);
        });

        const resources = document.getElementById("resources");
        resources.replaceChildren();
        data.resources.forEach(item => {
            const p = document.createElement("p");
            p.textContent = `${item.name}: ${item.available} available, ${item.allocated} allocated`;
            resources.appendChild(p);
        });

        const teams = document.getElementById("teams");
        teams.replaceChildren();
        data.teams.forEach(team => {
            const p = document.createElement("p");
            p.textContent = `${team.id} — ${team.name} — ${team.location} — ${team.status}`;
            teams.appendChild(p);
        });

        document.getElementById("analysis").textContent = JSON.stringify({
            population: data.population,
            allocation_summary: data.allocation_summary,
            incoming_queue_size: data.queue_size
        }, null, 2);
    } catch (error) {
        showMessage(error.message, true);
    }
}

document.getElementById("reportForm").addEventListener("submit", async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const payload = Object.fromEntries(new FormData(form));
    try {
        const result = await api("/api/reports", {
            method: "POST", body: JSON.stringify(payload)
        });
        showMessage(`Report created: ${result.report.id}`);
        form.reset();
        await loadDashboard();
    } catch (error) {
        showMessage(error.message, true);
    }
});

document.getElementById("teamForm").addEventListener("submit", async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const payload = Object.fromEntries(new FormData(form));
    try {
        const result = await api("/api/teams", {
            method: "POST", body: JSON.stringify(payload)
        });
        showMessage(`Team registered: ${result.team.id}`);
        form.reset();
        await loadDashboard();
    } catch (error) {
        showMessage(error.message, true);
    }
});

document.getElementById("allocationForm").addEventListener("submit", async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    const reportId = values.report_id.trim();
    delete values.report_id;

    const requested = {};
    for (const item of ["Food", "Water", "Medicine"]) {
        const amount = Number(values[item]);
        if (!Number.isSafeInteger(amount) || amount < 0) {
            showMessage("Enter valid non-negative whole-number quantities.", true);
            return;
        }
        requested[item] = amount;
    }

    try {
        await api(`/api/allocate/${encodeURIComponent(reportId)}`, {
            method: "POST", body: JSON.stringify(requested)
        });
        showMessage("Relief materials allocated successfully.");
        form.reset();
        await loadDashboard();
    } catch (error) {
        showMessage(error.message, true);
    }
});

document.getElementById("refreshButton").addEventListener("click", loadDashboard);

document.getElementById("weatherButton").addEventListener("click", async () => {
    const output = document.getElementById("weather");
    output.textContent = "Loading forecast...";
    try {
        const data = await api("/api/alerts");
        output.textContent = JSON.stringify(data, null, 2);
    } catch (error) {
        output.textContent = error.message;
    }
});

loadDashboard();
