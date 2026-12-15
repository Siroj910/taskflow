// Shared helpers used by every page.

// Calls the JSON API. Adds the CSRF token to write requests and turns errors into exceptions.
async function api(path, { method = "GET", body } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    headers["X-CSRFToken"] = document.querySelector('meta[name="csrf-token"]').content;
  }
  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: "same-origin",
  });
  if (res.status === 401 && !path.startsWith("/api/auth/login")) {
    window.location.href = "/login";
    throw new Error("Please log in");
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const err = new Error((data && data.error) || `Request failed (${res.status})`);
    err.status = res.status;
    err.fields = (data && data.fields) || {};
    throw err;
  }
  return data;
}

// Creates an element safely. Text is always set with textContent, never innerHTML,
// so user input can't inject HTML or scripts (XSS).
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child == null) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function showAlert(message, type = "danger") {
  const area = document.getElementById("alert-area");
  const alert = el("div", { class: `alert alert-${type} alert-dismissible fade show`, role: "alert" },
    message,
    el("button", { type: "button", class: "btn-close", "data-bs-dismiss": "alert", "aria-label": "Close" }));
  area.replaceChildren(alert);
  if (type === "success") setTimeout(() => alert.remove(), 3000);
}

// Shows server-side validation errors next to the matching inputs.
function showFieldErrors(form, fields, idPrefix = "") {
  for (const [name, message] of Object.entries(fields)) {
    const input = form.querySelector(`#${idPrefix}${name}`) || form.querySelector(`[name="${name}"]`);
    if (!input) continue;
    input.setCustomValidity(message);
    const feedback = input.parentElement.querySelector(".invalid-feedback");
    if (feedback) feedback.textContent = message;
    input.addEventListener("input", () => input.setCustomValidity(""), { once: true });
  }
  form.classList.add("was-validated");
}

function formatDate(iso) {
  if (!iso) return "";
  return new Date(iso + "T00:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

document.addEventListener("DOMContentLoaded", () => {
  const logout = document.getElementById("logout-btn");
  if (logout) {
    logout.addEventListener("click", async () => {
      await api("/api/auth/logout", { method: "POST" });
      window.location.href = "/";
    });
  }
});
