const TOKEN_KEY = "sms_auth_token";
const USER_KEY = "sms_auth_user";

let mode = "login";

const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const nameField = document.getElementById("name-field");
const fullNameInput = document.getElementById("full-name");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const authHeading = document.getElementById("auth-heading");
const authSubmit = document.getElementById("auth-submit");
const authAlert = document.getElementById("auth-alert");
const authForm = document.getElementById("auth-form");
const fillDemoBtn = document.getElementById("fill-demo");
const demoBox = document.getElementById("demo-box");
const supabaseNote = document.getElementById("supabase-note");

function showAlert(message, type = "error") {
  authAlert.textContent = message;
  authAlert.className = `alert visible ${type === "success" ? "alert-success" : "alert-error"}`;
}

function clearAlert() {
  authAlert.className = "alert";
  authAlert.textContent = "";
}

function setMode(nextMode) {
  mode = nextMode;
  clearAlert();
  const isRegister = mode === "register";

  tabLogin.classList.toggle("active", !isRegister);
  tabRegister.classList.toggle("active", isRegister);
  tabLogin.setAttribute("aria-selected", String(!isRegister));
  tabRegister.setAttribute("aria-selected", String(isRegister));

  nameField.classList.toggle("hidden", !isRegister);
  fullNameInput.required = isRegister;

  authHeading.textContent = isRegister ? "Create a store account" : "Sign in to your store";
  authSubmit.textContent = isRegister ? "Create Account" : "Sign In";
}

tabLogin.addEventListener("click", () => setMode("login"));
tabRegister.addEventListener("click", () => setMode("register"));

fillDemoBtn.addEventListener("click", () => {
  setMode("login");
  emailInput.value = "admin@store.com";
  passwordInput.value = "Store@123";
  clearAlert();
});

async function checkExistingSession() {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return;
  try {
    const res = await fetch("/api/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      window.location.href = "/index.html";
    }
  } catch {
    // Ignore transient errors on login page load
  }
}

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAlert();
  authSubmit.disabled = true;
  authSubmit.textContent = mode === "register" ? "Creating account..." : "Signing in...";

  const endpoint = mode === "register" ? "/api/auth/register" : "/api/auth/login";
  const payload =
    mode === "register"
      ? {
          full_name: fullNameInput.value.trim(),
          email: emailInput.value.trim(),
          password: passwordInput.value,
        }
      : {
          email: emailInput.value.trim(),
          password: passwordInput.value,
        };

  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Authentication failed.");
    }

    if (data.pending_confirmation) {
      showAlert(data.message || "Check your email to confirm your account, then sign in.", "success");
      setMode("login");
      return;
    }

    localStorage.setItem(TOKEN_KEY, data.access_token);
    localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    showAlert("Authenticated! Redirecting to dashboard...", "success");
    window.location.href = "/index.html";
  } catch (err) {
    showAlert(err.message || "Unable to sign in.");
  } finally {
    authSubmit.disabled = false;
    authSubmit.textContent = mode === "register" ? "Create Account" : "Sign In";
  }
});

async function checkStorageMode() {
  try {
    const res = await fetch("/api/health");
    if (!res.ok) return;
    const data = await res.json();
    if (data.storage_mode === "supabase_auth") {
      demoBox?.classList.add("hidden");
      supabaseNote?.classList.remove("hidden");
    }
  } catch {
    // Ignore transient health check failures
  }
}

checkStorageMode();
checkExistingSession();
