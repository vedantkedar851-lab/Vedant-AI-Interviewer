const errorBox = document.getElementById("authError");
const togglePassword = document.getElementById("togglePassword");
const password = document.getElementById("password");

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

togglePassword?.addEventListener("click", () => {
  const visible = password.type === "text";
  password.type = visible ? "password" : "text";
  togglePassword.textContent = visible ? "Show" : "Hide";
});

async function submitAuth(form, endpoint) {
  const submit = form.querySelector("button[type='submit']");
  const data = Object.fromEntries(new FormData(form).entries());
  const originalLabel = submit.dataset.originalLabel || submit.firstChild.textContent;
  submit.dataset.originalLabel = originalLabel;
  errorBox.hidden = true;

  if (!form.checkValidity()) {
    form.reportValidity();
    return;
  }

  submit.disabled = true;
  submit.firstChild.textContent = endpoint.includes("signup") ? "Creating account " : "Signing in ";
  try {
    const response = await fetch(`/api/v1/auth/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Authentication failed.");
    window.location.assign(result.redirect || "/dashboard");
  } catch (error) {
    showError(error.message);
  } finally {
    submit.firstChild.textContent = originalLabel;
    submit.disabled = false;
  }
}

document.getElementById("loginForm")?.addEventListener("submit", (event) => {
  event.preventDefault();
  submitAuth(event.currentTarget, "login");
});

document.getElementById("signupForm")?.addEventListener("submit", (event) => {
  event.preventDefault();
  submitAuth(event.currentTarget, "signup");
});
