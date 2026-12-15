// Login and registration forms: validate in the browser first, then call the API.
document.addEventListener("DOMContentLoaded", () => {
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  if (loginForm) {
    loginForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      loginForm.classList.add("was-validated");
      if (!loginForm.checkValidity()) return;
      const button = loginForm.querySelector("button[type=submit]");
      button.disabled = true;
      try {
        await api("/api/auth/login", {
          method: "POST",
          body: { email: loginForm.email.value.trim(), password: loginForm.password.value },
        });
        window.location.href = "/dashboard";
      } catch (err) {
        showAlert(err.status === 429 ? "Too many attempts. Wait a minute and try again." : err.message);
      } finally {
        button.disabled = false;
      }
    });
  }

  if (registerForm) {
    const { password, confirm } = registerForm;
    const checkMatch = () =>
      confirm.setCustomValidity(confirm.value === password.value ? "" : "Passwords don't match");
    password.addEventListener("input", checkMatch);
    confirm.addEventListener("input", checkMatch);

    registerForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      checkMatch();
      registerForm.classList.add("was-validated");
      if (!registerForm.checkValidity()) return;
      const button = registerForm.querySelector("button[type=submit]");
      button.disabled = true;
      try {
        await api("/api/auth/register", {
          method: "POST",
          body: {
            name: registerForm.name.value.trim(),
            email: registerForm.email.value.trim(),
            password: password.value,
          },
        });
        window.location.href = "/dashboard";
      } catch (err) {
        if (err.status === 422) showFieldErrors(registerForm, err.fields);
        else showAlert(err.message);
      } finally {
        button.disabled = false;
      }
    });
  }
});
