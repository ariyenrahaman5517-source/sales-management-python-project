const TOKEN_KEY = "sms_auth_token";
const USER_KEY = "sms_auth_user";

let mode = "login";
let isSupabaseAuth = false;
let recoveryAccessToken = "";

const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const nameField = document.getElementById("name-field");
const emailField = document.getElementById("email-field");
const passwordField = document.getElementById("password-field");
const passwordLabel = document.getElementById("password-label");
const fullNameInput = document.getElementById("full-name");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const forgotBtn = document.getElementById("forgot-btn");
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
  const isForgot = mode === "forgot";
  const isRecovery = mode === "recovery";

  tabLogin.classList.toggle("active", mode === "login");
  tabRegister.classList.toggle("active", isRegister);
  tabLogin.setAttribute("aria-selected", String(mode === "login"));
  tabRegister.setAttribute("aria-selected", String(isRegister));

  nameField.classList.toggle("hidden", !isRegister);
  fullNameInput.required = isRegister;

  emailField.classList.toggle("hidden", isRecovery);
  emailInput.required = !isRecovery;

  passwordField.classList.toggle("hidden", isForgot);
  passwordInput.required = !isForgot;
  passwordLabel.textContent = isRecovery ? "New Password" : "Password";
  passwordInput.placeholder = isRecovery ? "Enter your new password (min 6 chars)" : "Enter your password";

  if (forgotBtn) {
    forgotBtn.classList.toggle("hidden", !(isSupabaseAuth && mode === "login"));
  }

  if (isRegister) {
    authHeading.textContent = "Create a store account";
    authSubmit.textContent = "Create Account";
  } else if (isForgot) {
    authHeading.textContent = "Reset your password";
    authSubmit.textContent = "Send Reset Link";
  } else if (isRecovery) {
    authHeading.textContent = "Set a new password";
    authSubmit.textContent = "Update Password";
  } else {
    authHeading.textContent = "Sign in to your store";
    authSubmit.textContent = "Sign In";
  }
}

tabLogin.addEventListener("click", () => setMode("login"));
tabRegister.addEventListener("click", () => setMode("register"));
forgotBtn?.addEventListener("click", () => setMode("forgot"));

fillDemoBtn.addEventListener("click", () => {
  setMode("login");
  emailInput.value = "admin@store.com";
  passwordInput.value = "Store@123";
  clearAlert();
});

async function handleHashCallback() {
  if (!window.location.hash || window.location.hash.length < 2) return;
  const params = new URLSearchParams(window.location.hash.slice(1));
  const accessToken = params.get("access_token");
  const type = params.get("type");
  const errorDesc = params.get("error_description");

  if (errorDesc) {
    showAlert(errorDesc.replaceAll("+", " "));
    history.replaceState(null, "", window.location.pathname);
    return;
  }

  if (!accessToken) return;

  if (type === "recovery") {
    recoveryAccessToken = accessToken;
    setMode("recovery");
    showAlert("Email verified. Enter your new password below.", "success");
    history.replaceState(null, "", window.location.pathname);
  } else if (type === "signup" || type === "magiclink") {
    localStorage.setItem(TOKEN_KEY, accessToken);
    history.replaceState(null, "", window.location.pathname);
    window.location.href = "/index.html";
  }
}

async function checkExistingSession() {
  if (mode === "recovery") return;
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

  let endpoint = "/api/auth/login";
  let payload = {
    email: emailInput.value.trim(),
    password: passwordInput.value,
  };
  let busyLabel = "Signing in...";

  if (mode === "register") {
    endpoint = "/api/auth/register";
    payload = {
      full_name: fullNameInput.value.trim(),
      email: emailInput.value.trim(),
      password: passwordInput.value,
    };
    busyLabel = "Creating account...";
  } else if (mode === "forgot") {
    endpoint = "/api/auth/forgot-password";
    payload = {
      email: emailInput.value.trim(),
      redirect_to: `${window.location.origin}/login`,
    };
    busyLabel = "Sending reset link...";
  } else if (mode === "recovery") {
    endpoint = "/api/auth/reset-password";
    payload = {
      access_token: recoveryAccessToken,
      new_password: passwordInput.value,
    };
    busyLabel = "Updating password...";
  }

  authSubmit.textContent = busyLabel;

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

    if (mode === "forgot") {
      showAlert(data.message || "Reset link sent! Check your email inbox.", "success");
      return;
    }

    if (mode === "recovery") {
      recoveryAccessToken = "";
      passwordInput.value = "";
      setMode("login");
      showAlert(data.message || "Password updated! Sign in with your new password.", "success");
      return;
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
    showAlert(err.message || "Unable to complete request.");
  } finally {
    authSubmit.disabled = false;
    if (mode === "register") authSubmit.textContent = "Create Account";
    else if (mode === "forgot") authSubmit.textContent = "Send Reset Link";
    else if (mode === "recovery") authSubmit.textContent = "Update Password";
    else authSubmit.textContent = "Sign In";
  }
});

async function checkStorageMode() {
  try {
    const res = await fetch("/api/health");
    if (!res.ok) return;
    const data = await res.json();
    if (data.storage_mode === "supabase_auth") {
      isSupabaseAuth = true;
      demoBox?.classList.add("hidden");
      supabaseNote?.classList.remove("hidden");
      if (forgotBtn && mode === "login") {
        forgotBtn.classList.remove("hidden");
      }
    }
  } catch {
    // Ignore transient health check failures
  }
}

handleHashCallback();
checkStorageMode();
checkExistingSession();
