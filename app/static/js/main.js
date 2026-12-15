// Landing page: shows that the backend API is reachable.
document.addEventListener("DOMContentLoaded", async () => {
  const badge = document.getElementById("api-status");
  if (!badge) return;
  try {
    const data = await api("/api/health");
    badge.textContent = data.status;
    badge.className = "badge text-bg-success";
  } catch {
    badge.textContent = "unreachable";
    badge.className = "badge text-bg-danger";
  }
});
