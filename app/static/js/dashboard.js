// Dashboard: lists the user's projects with task counts and creates new projects.
const STATUSES = ["todo", "in_progress", "done"];

function projectCard(project) {
  const counts = project.task_counts;
  const total = STATUSES.reduce((sum, s) => sum + counts[s], 0);
  const percent = total ? Math.round((counts.done / total) * 100) : 0;
  const bar = el("div", { class: "progress-bar bg-success" });
  bar.style.width = `${percent}%`;

  return el("div", { class: "col-sm-6 col-lg-4" },
    el("a", { href: `/projects/${project.id}`, class: "card h-100 text-decoration-none text-body project-card" },
      el("div", { class: "card-body" },
        el("h2", { class: "h5 card-title" }, project.title),
        el("p", { class: "card-text text-secondary small" }, project.description || "No description"),
        el("div", { class: "progress mb-2", role: "progressbar", "aria-label": "Progress",
                    "aria-valuenow": percent, "aria-valuemin": 0, "aria-valuemax": 100 }, bar),
        el("div", { class: "d-flex justify-content-between small text-secondary" },
          el("span", {}, `${counts.done}/${total} tasks done`),
          el("span", {}, `${project.members.length} member${project.members.length === 1 ? "" : "s"}`)),
      ),
    ),
  );
}

async function loadProjects() {
  const { projects } = await api("/api/projects");
  const list = document.getElementById("project-list");
  list.replaceChildren(...projects.map(projectCard));
  document.getElementById("empty-state").classList.toggle("d-none", projects.length > 0);

  document.getElementById("stat-projects").textContent = projects.length;
  for (const status of STATUSES) {
    document.getElementById(`stat-${status}`).textContent =
      projects.reduce((sum, p) => sum + p.task_counts[status], 0);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("project-form");
  const modal = bootstrap.Modal.getOrCreateInstance("#project-modal");

  document.getElementById("project-modal").addEventListener("hidden.bs.modal", () => {
    form.reset();
    form.classList.remove("was-validated");
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    form.classList.add("was-validated");
    if (!form.checkValidity()) return;
    try {
      const { project } = await api("/api/projects", {
        method: "POST",
        body: { title: form.title.value.trim(), description: form.description.value.trim() },
      });
      modal.hide();
      window.location.href = `/projects/${project.id}`;
    } catch (err) {
      if (err.status === 422) showFieldErrors(form, err.fields, "p-");
      else showAlert(err.message);
    }
  });

  loadProjects().catch((err) => showAlert(err.message));
});
