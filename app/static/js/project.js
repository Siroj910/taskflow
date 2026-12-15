// Project page: board and list views, filters, drag and drop, task/project/member CRUD and comments.
const root = document.getElementById("project-root");
const projectId = Number(root.dataset.projectId);
let project = null;
let tasks = [];
let myId = null;
let view = localStorage.getItem("taskflow-view") || "board";
let sort = { key: "status", dir: 1 };
let searchTimer = null;

const taskModal = () => bootstrap.Modal.getOrCreateInstance("#task-modal");
const LABELS = { todo: "To do", in_progress: "In progress", done: "Done" };
const STATUS_ORDER = { todo: 0, in_progress: 1, done: 2 };
const PRIORITY_ORDER = { high: 0, medium: 1, low: 2 };
const PRIORITY_BADGE = { high: "text-bg-danger", medium: "text-bg-warning", low: "text-bg-info" };

function today() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
const isOverdue = (t) => t.due_date && t.status !== "done" && t.due_date < today();

// ---------- filters ----------

function filterParams() {
  const params = new URLSearchParams();
  const q = document.getElementById("search").value.trim();
  if (q) params.set("q", q);
  for (const [id, key] of [["f-assignee", "assignee"], ["f-priority", "priority"], ["f-due", "due"]]) {
    const value = document.getElementById(id).value;
    if (value) params.set(key, value);
  }
  return params;
}

async function refreshTasks() {
  const params = filterParams();
  document.getElementById("clear-filters").classList.toggle("d-none", [...params.keys()].length === 0);
  const data = await api(`/api/projects/${projectId}/tasks?${params}`);
  tasks = data.tasks;
  render();
}

// ---------- board view ----------

function taskCard(task) {
  const overdue = isOverdue(task);
  return el("article", {
    class: `card task-card priority-${task.priority}`,
    tabindex: "0",
    role: "button",
    draggable: "true",
    dataset: { id: task.id },
    "aria-label": `Edit task ${task.title}`,
    onclick: () => openTaskModal(task),
    onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openTaskModal(task); } },
    ondragstart: (e) => {
      e.dataTransfer.setData("text/plain", String(task.id));
      e.dataTransfer.effectAllowed = "move";
      e.currentTarget.classList.add("dragging");
    },
    ondragend: (e) => e.currentTarget.classList.remove("dragging"),
  },
    el("div", { class: "card-body p-2" },
      el("div", { class: "fw-semibold" }, task.title),
      el("div", { class: "d-flex flex-wrap gap-2 small text-secondary mt-1" },
        el("span", { class: "text-capitalize" }, task.priority),
        task.due_date ? el("span", { class: overdue ? "overdue" : "" }, (overdue ? "Overdue · " : "Due ") + formatDate(task.due_date)) : null,
        task.assignee ? el("span", {}, "· " + task.assignee.name) : null,
        task.comment_count ? el("span", { "aria-label": `${task.comment_count} comments` }, `· 💬 ${task.comment_count}`) : null,
      ),
    ),
  );
}

function renderBoard() {
  for (const status of Object.keys(LABELS)) {
    const column = document.querySelector(`.dropzone[data-status="${status}"]`);
    const items = tasks.filter((t) => t.status === status);
    column.replaceChildren(...(items.length ? items.map(taskCard)
      : [el("p", { class: "text-secondary small mb-0" }, "No tasks")]));
    document.getElementById(`count-${status}`).textContent = items.length;
  }
}

// Drag and drop: dropping a card on another column changes its status with a PATCH request.
function setupDragAndDrop() {
  document.querySelectorAll(".dropzone").forEach((zone) => {
    zone.addEventListener("dragover", (e) => { e.preventDefault(); zone.classList.add("drag-over"); });
    zone.addEventListener("dragleave", (e) => {
      if (!zone.contains(e.relatedTarget)) zone.classList.remove("drag-over");
    });
    zone.addEventListener("drop", async (e) => {
      e.preventDefault();
      zone.classList.remove("drag-over");
      const id = Number(e.dataTransfer.getData("text/plain"));
      const task = tasks.find((t) => t.id === id);
      const status = zone.dataset.status;
      if (!task || task.status === status) return;
      const previous = task.status;
      task.status = status;       // optimistic update: move the card immediately
      render();
      try {
        await api(`/api/tasks/${id}`, { method: "PATCH", body: { status } });
        await reloadProject();
      } catch (err) {
        task.status = previous;   // put it back if the server refused
        render();
        showAlert(err.message);
      }
    });
  });
}

// ---------- list view ----------

function sortValue(task, key) {
  switch (key) {
    case "status": return STATUS_ORDER[task.status];
    case "priority": return PRIORITY_ORDER[task.priority];
    case "due_date": return task.due_date || "9999-12-31";
    case "assignee": return task.assignee ? task.assignee.name.toLowerCase() : "~";
    default: return task.title.toLowerCase();
  }
}

function renderList() {
  const sorted = [...tasks].sort((a, b) => {
    const x = sortValue(a, sort.key), y = sortValue(b, sort.key);
    return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
  });
  document.querySelectorAll(".sort-btn").forEach((btn) => {
    if (btn.dataset.sort === sort.key) btn.setAttribute("aria-sort", sort.dir === 1 ? "ascending" : "descending");
    else btn.removeAttribute("aria-sort");
  });

  const body = document.getElementById("list-body");
  if (!sorted.length) {
    body.replaceChildren(el("tr", {}, el("td", { colspan: "5", class: "text-center text-secondary py-4" }, "No tasks match")));
    return;
  }
  body.replaceChildren(...sorted.map((task) => {
    const statusSelect = el("select", {
      class: "form-select form-select-sm w-auto", "aria-label": `Status of ${task.title}`,
      onclick: (e) => e.stopPropagation(),
      onchange: async (e) => {
        try {
          await api(`/api/tasks/${task.id}`, { method: "PATCH", body: { status: e.target.value } });
          await reloadProject();
        } catch (err) { showAlert(err.message); }
      },
    }, ...Object.entries(LABELS).map(([v, l]) => {
      const opt = el("option", { value: v }, l);
      if (v === task.status) opt.selected = true;
      return opt;
    }));
    return el("tr", { tabindex: "0", onclick: () => openTaskModal(task),
                      onkeydown: (e) => { if (e.key === "Enter") openTaskModal(task); } },
      el("td", { class: "fw-semibold" }, task.title,
        task.comment_count ? el("span", { class: "text-secondary small ms-2" }, `💬 ${task.comment_count}`) : null),
      el("td", {}, statusSelect),
      el("td", {}, el("span", { class: `badge priority-pill text-capitalize ${PRIORITY_BADGE[task.priority]}` }, task.priority)),
      el("td", { class: "d-none d-sm-table-cell" + (isOverdue(task) ? " text-danger fw-semibold" : "") }, task.due_date ? formatDate(task.due_date) : "—"),
      el("td", { class: "d-none d-md-table-cell" }, task.assignee ? task.assignee.name : el("span", { class: "text-secondary" }, "Unassigned")),
    );
  }));
}

function render() {
  document.getElementById("board").classList.toggle("d-none", view !== "board");
  document.getElementById("list").classList.toggle("d-none", view !== "list");
  if (view === "board") renderBoard(); else renderList();
}

// ---------- project header, members ----------

function renderProject() {
  document.title = `${project.title} · TaskFlow`;
  document.getElementById("project-title").textContent = project.title;
  document.getElementById("crumb-title").textContent = project.title;
  document.getElementById("project-description").textContent = project.description || "";
  const isOwner = project.role_mine === "owner";
  document.querySelectorAll(".owner-only").forEach((b) => b.classList.toggle("d-none", !isOwner));

  const total = project.tasks.length;
  const done = project.tasks.filter((t) => t.status === "done").length;
  const percent = total ? Math.round((done / total) * 100) : 0;
  document.getElementById("progress-bar").style.width = `${percent}%`;
  document.getElementById("progress").setAttribute("aria-valuenow", percent);
  document.getElementById("progress-text").textContent = `${done} of ${total} tasks done (${percent}%)`;

  const assignee = document.getElementById("t-assignee");
  assignee.replaceChildren(el("option", { value: "" }, "Unassigned"),
    ...project.members.map((m) => el("option", { value: m.user.id }, m.user.name)));

  const filter = document.getElementById("f-assignee");
  const chosen = filter.value;
  filter.replaceChildren(
    el("option", { value: "" }, "Anyone"), el("option", { value: "me" }, "Assigned to me"),
    el("option", { value: "none" }, "Unassigned"),
    ...project.members.filter((m) => m.user.id !== myId).map((m) => el("option", { value: m.user.id }, m.user.name)));
  filter.value = chosen;

  const list = document.getElementById("member-list");
  list.replaceChildren(...project.members.map((m) =>
    el("li", { class: "list-group-item d-flex justify-content-between align-items-center" },
      el("span", {}, `${m.user.name} `, el("span", { class: "text-secondary small" }, m.user.email)),
      m.role === "owner"
        ? el("span", { class: "badge text-bg-primary" }, "Owner")
        : el("button", { class: "btn btn-sm btn-outline-danger", onclick: () => removeMember(m.user) }, "Remove"),
    )));
}

async function reloadProject() {
  const { project: p } = await api(`/api/projects/${projectId}`);
  project = p;
  project.role_mine = (project.members.find((m) => m.user.id === myId) || {}).role;
  renderProject();
  await refreshTasks();
}

async function load() {
  const { user } = await api("/api/auth/me");
  myId = user.id;
  await reloadProject();
}

// ---------- task modal + comments ----------

function commentItem(comment) {
  const canDelete = comment.author.id === myId || project.role_mine === "owner";
  return el("li", { class: "comment" },
    el("div", { class: "d-flex justify-content-between small" },
      el("strong", {}, comment.author.name),
      el("span", { class: "text-secondary" },
        new Date(comment.created_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }),
        canDelete ? el("button", { type: "button", class: "btn btn-link btn-sm p-0 ms-2 text-danger",
          "aria-label": "Delete comment", onclick: () => deleteComment(comment) }, "Delete") : null)),
    el("div", { class: "comment-body small" }, comment.body));
}

async function loadComments(taskId) {
  const { comments } = await api(`/api/tasks/${taskId}/comments`);
  const list = document.getElementById("comment-list");
  list.replaceChildren(...(comments.length ? comments.map(commentItem)
    : [el("li", { class: "text-secondary small" }, "No comments yet")]));
}

async function sendComment() {
  const taskId = document.getElementById("t-id").value;
  const input = document.getElementById("c-body");
  const body = input.value.trim();
  if (!body) { input.focus(); return; }
  try {
    await api(`/api/tasks/${taskId}/comments`, { method: "POST", body: { body } });
    input.value = "";
    await loadComments(taskId);
    await refreshTasks();
  } catch (err) { showAlert(err.message); }
}

async function deleteComment(comment) {
  if (!window.confirm("Delete this comment?")) return;
  await api(`/api/comments/${comment.id}`, { method: "DELETE" });
  await loadComments(comment.task_id);
  await refreshTasks();
}

function openTaskModal(task = null) {
  const form = document.getElementById("task-form");
  form.reset();
  form.classList.remove("was-validated");
  document.getElementById("task-modal-title").textContent = task ? "Edit task" : "New task";
  document.getElementById("t-id").value = task ? task.id : "";
  document.getElementById("t-title").value = task ? task.title : "";
  document.getElementById("t-description").value = task ? task.description || "" : "";
  document.getElementById("t-status").value = task ? task.status : "todo";
  document.getElementById("t-priority").value = task ? task.priority : "medium";
  document.getElementById("t-due").value = task ? task.due_date || "" : "";
  document.getElementById("t-due").min = task ? "" : today();
  document.getElementById("t-assignee").value = task && task.assignee ? task.assignee.id : "";
  document.getElementById("t-delete").classList.toggle("d-none", !task);
  document.getElementById("comments-section").classList.toggle("d-none", !task);
  document.getElementById("c-body").value = "";
  if (task) loadComments(task.id).catch((e) => showAlert(e.message));
  taskModal().show();
}

async function saveTask(event) {
  event.preventDefault();
  const form = event.target;
  form.classList.add("was-validated");
  if (!form.checkValidity()) return;
  const id = document.getElementById("t-id").value;
  const assignee = document.getElementById("t-assignee").value;
  const body = {
    title: document.getElementById("t-title").value.trim(),
    description: document.getElementById("t-description").value.trim(),
    status: document.getElementById("t-status").value,
    priority: document.getElementById("t-priority").value,
    due_date: document.getElementById("t-due").value || null,
    assignee_id: assignee ? Number(assignee) : null,
  };
  try {
    if (id) await api(`/api/tasks/${id}`, { method: "PATCH", body });
    else await api(`/api/projects/${projectId}/tasks`, { method: "POST", body });
    taskModal().hide();
    showAlert(id ? "Task updated" : "Task created", "success");
    await reloadProject();
  } catch (err) {
    if (err.status === 422) {
      const map = { title: "t-title", description: "t-description", due_date: "t-due" };
      const fields = Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [map[k] || k, v]));
      showFieldErrors(form, fields);
    } else showAlert(err.message);
  }
}

async function deleteTask() {
  const id = document.getElementById("t-id").value;
  if (!id || !window.confirm("Delete this task and its comments?")) return;
  await api(`/api/tasks/${id}`, { method: "DELETE" });
  taskModal().hide();
  showAlert("Task deleted", "success");
  await reloadProject();
}

async function removeMember(user) {
  if (!window.confirm(`Remove ${user.name} from this project? Their tasks become unassigned.`)) return;
  await api(`/api/projects/${projectId}/members/${user.id}`, { method: "DELETE" });
  await reloadProject();
}

// ---------- wiring ----------

document.addEventListener("DOMContentLoaded", () => {
  setupDragAndDrop();
  document.getElementById(`view-${view}`).checked = true;
  document.querySelectorAll('input[name="view"]').forEach((radio) =>
    radio.addEventListener("change", (e) => {
      view = e.target.value;
      localStorage.setItem("taskflow-view", view);
      render();
    }));
  document.querySelectorAll(".sort-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      sort = { key: btn.dataset.sort, dir: sort.key === btn.dataset.sort ? -sort.dir : 1 };
      renderList();
    }));

  const onFilter = () => refreshTasks().catch((e) => showAlert(e.message));
  ["f-assignee", "f-priority", "f-due"].forEach((id) => document.getElementById(id).addEventListener("change", onFilter));
  document.getElementById("search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(onFilter, 250);
  });
  document.getElementById("clear-filters").addEventListener("click", () => {
    ["search", "f-assignee", "f-priority", "f-due"].forEach((id) => { document.getElementById(id).value = ""; });
    onFilter();
  });

  document.getElementById("new-task-btn").addEventListener("click", () => openTaskModal());
  document.getElementById("task-form").addEventListener("submit", saveTask);
  document.getElementById("t-delete").addEventListener("click", () => deleteTask().catch((e) => showAlert(e.message)));
  document.getElementById("c-send").addEventListener("click", sendComment);
  document.getElementById("c-body").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendComment(); }
  });

  // Edit project
  const editForm = document.getElementById("edit-project-form");
  const editModal = bootstrap.Modal.getOrCreateInstance("#edit-project-modal");
  document.getElementById("edit-project-btn").addEventListener("click", () => {
    editForm.classList.remove("was-validated");
    document.getElementById("ep-title").value = project.title;
    document.getElementById("ep-description").value = project.description || "";
    editModal.show();
  });
  editForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    editForm.classList.add("was-validated");
    if (!editForm.checkValidity()) return;
    try {
      await api(`/api/projects/${projectId}`, {
        method: "PATCH",
        body: {
          title: document.getElementById("ep-title").value.trim(),
          description: document.getElementById("ep-description").value.trim(),
        },
      });
      editModal.hide();
      await reloadProject();
    } catch (err) {
      if (err.status === 422) showFieldErrors(editForm, err.fields, "ep-");
      else showAlert(err.message);
    }
  });

  // Delete project
  document.getElementById("delete-project-btn").addEventListener("click", async () => {
    if (!window.confirm("Delete this project and all its tasks? This can't be undone.")) return;
    try {
      await api(`/api/projects/${projectId}`, { method: "DELETE" });
      window.location.href = "/dashboard";
    } catch (err) { showAlert(err.message); }
  });

  // Add member
  const memberForm = document.getElementById("member-form");
  memberForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    memberForm.classList.add("was-validated");
    if (!memberForm.checkValidity()) return;
    try {
      await api(`/api/projects/${projectId}/members`, {
        method: "POST", body: { email: document.getElementById("m-email").value.trim() },
      });
      memberForm.reset();
      memberForm.classList.remove("was-validated");
      await reloadProject();
    } catch (err) { showAlert(err.message); }
  });

  load().catch((err) => {
    if (err.status === 404) {
      root.replaceChildren(el("div", { class: "text-center py-5" },
        el("h1", { class: "h4" }, "Project not found"),
        el("a", { href: "/dashboard" }, "Back to dashboard")));
    } else showAlert(err.message);
  });
});
