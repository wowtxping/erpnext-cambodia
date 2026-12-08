(function () {
	"use strict";

	if (window.__cxLoginRememberMeLoaded) {
		return;
	}
	window.__cxLoginRememberMeLoaded = true;

	const STORAGE_FLAG_KEY = "cx_login_remember_me";
	const STORAGE_EMAIL_KEY = "cx_login_saved_email";
	const LEGACY_PASSWORD_KEY = "cx_login_saved_password";
	const STYLE_ID = "cx-remember-me-style";

	let pendingRememberMe = null;

	function storageGet(key) {
		try {
			return window.localStorage ? window.localStorage.getItem(key) : null;
		} catch (e) {
			return null;
		}
	}

	function storageSet(key, value) {
		try {
			if (window.localStorage) {
				window.localStorage.setItem(key, value);
			}
		} catch (e) {
			// Ignore storage errors in restricted browsing modes
		}
	}

	function storageRemove(key) {
		try {
			if (window.localStorage) {
				window.localStorage.removeItem(key);
			}
		} catch (e) {
			// Ignore storage errors in restricted browsing modes
		}
	}

	function getRememberMeLabel() {
		const lang = (document.documentElement && document.documentElement.getAttribute("lang")) || "";
		if (/^zh/i.test(lang)) {
			return "记住我";
		}
		if (typeof window.__ === "function") {
			return window.__("Remember me");
		}
		return "Remember me";
	}

	function injectStyles() {
		if (document.getElementById(STYLE_ID)) {
			return;
		}
		const style = document.createElement("style");
		style.id = STYLE_ID;
		style.textContent = [
			".cx-login-meta-row {",
			"  display: flex;",
			"  align-items: center;",
			"  justify-content: space-between;",
			"  gap: 12px;",
			"  width: 100%;",
			"  margin-bottom: 0;",
			"}",
			".cx-remember-me-label {",
			"  display: inline-flex;",
			"  align-items: center;",
			"  gap: 8px;",
			"  margin: 0;",
			"  cursor: pointer;",
			"  user-select: none;",
			"  font-weight: 400;",
			"  font-size: 13px;",
			"  line-height: 1.4;",
			"  color: var(--text-muted, #6b7280);",
			"}",
			"#login_remember_me {",
			"  width: 16px;",
			"  height: 16px;",
			"  margin: 0;",
			"  cursor: pointer;",
			"  accent-color: var(--primary, #171717);",
			"  flex-shrink: 0;",
			"}",
			".cx-login-meta-row a[href='#forgot'] {",
			"  margin-left: auto;",
			"}",
		].join("\n");
		(document.head || document.documentElement).appendChild(style);
	}

	function saveRememberedEmail(email) {
		if (email) {
			storageSet(STORAGE_EMAIL_KEY, email);
		}
	}

	function clearRememberedCredentials() {
		storageRemove(STORAGE_EMAIL_KEY);
		storageRemove(LEGACY_PASSWORD_KEY);
	}

	function syncStorageFromCheckbox(checkbox, emailInput) {
		const checked = Boolean(checkbox && checkbox.checked);
		pendingRememberMe = checked;
		storageSet(STORAGE_FLAG_KEY, checked ? "1" : "0");
		if (checked) {
			const email = emailInput && emailInput.value ? emailInput.value.trim() : "";
			saveRememberedEmail(email);
		} else {
			clearRememberedCredentials();
		}
	}

	function mountRememberMe() {
		const form = document.querySelector(".form-login");
		const emailInput = form ? form.querySelector("#login_email") : null;
		if (!form || !emailInput) {
			return;
		}

		injectStyles();

		let checkbox = document.getElementById("login_remember_me");
		if (!checkbox) {
			const label = document.createElement("label");
			label.className = "cx-remember-me-label";
			label.setAttribute("for", "login_remember_me");

			checkbox = document.createElement("input");
			checkbox.type = "checkbox";
			checkbox.id = "login_remember_me";
			checkbox.name = "remember_me";

			const textSpan = document.createElement("span");
			textSpan.textContent = getRememberMeLabel();

			label.appendChild(checkbox);
			label.appendChild(textSpan);

			const forgotLink = form.querySelector('a[href="#forgot"]');
			if (forgotLink && forgotLink.parentElement) {
				const row = forgotLink.parentElement;
				row.classList.add("cx-login-meta-row");
				row.classList.remove("text-right");
				row.insertBefore(label, forgotLink);
			} else {
				const row = document.createElement("div");
				row.className = "cx-login-meta-row";
				row.appendChild(label);
				const cardBody = form.querySelector(".page-card-body") || form;
				const actions = cardBody.querySelector(".page-card-actions");
				if (actions) {
					cardBody.insertBefore(row, actions);
				} else {
					cardBody.appendChild(row);
				}
			}

			storageRemove(LEGACY_PASSWORD_KEY);
			const savedFlag = storageGet(STORAGE_FLAG_KEY);
			const savedEmail = (storageGet(STORAGE_EMAIL_KEY) || "").trim();
			const passwordInput = form.querySelector("#login_password");
			const shouldRemember = savedFlag === "1";
			checkbox.checked = shouldRemember;
			pendingRememberMe = shouldRemember;

			if (shouldRemember) {
				if (savedEmail && !emailInput.value.trim()) {
					emailInput.value = savedEmail;
					emailInput.dispatchEvent(new Event("input", { bubbles: true }));
					emailInput.dispatchEvent(new Event("change", { bubbles: true }));
				}
				const hasEmail = Boolean(emailInput.value && emailInput.value.trim());
				const hasPassword = Boolean(passwordInput && passwordInput.value);
				try {
					if (hasEmail && hasPassword) {
						const submitBtn = form.querySelector('button[type="submit"], .btn-login');
						if (submitBtn) {
							submitBtn.focus();
						}
					} else if (hasEmail && passwordInput && !hasPassword) {
						passwordInput.focus();
					}
				} catch (e) {
					// Ignore focus failures
				}
			}

			checkbox.addEventListener("change", function () {
				syncStorageFromCheckbox(checkbox, emailInput);
			});

			emailInput.addEventListener("change", function () {
				if (checkbox.checked && emailInput.value.trim()) {
					storageSet(STORAGE_EMAIL_KEY, emailInput.value.trim());
				}
			});
		} else {
			pendingRememberMe = Boolean(checkbox.checked);
		}
	}

	function wrapLoginCall() {
		if (!window.login || typeof window.login.call !== "function") {
			return;
		}
		if (window.login.call.__cxRememberMeWrapped) {
			return;
		}

		const origCall = window.login.call;
		const wrappedCall = function (args, callback, url) {
			const isLoginRequest = (args && args.cmd === "login") || url === "/api/method/login";
			if (isLoginRequest) {
				const checkbox = document.getElementById("login_remember_me");
				const emailInput = document.getElementById("login_email");
				const remember = checkbox ? Boolean(checkbox.checked) : Boolean(pendingRememberMe);
				pendingRememberMe = remember;

				if (args && typeof args === "object") {
					args.remember_me = remember ? 1 : 0;
				}

				const email = (
					(emailInput && emailInput.value) ||
					(args && args.usr) ||
					""
				).trim();

				storageSet(STORAGE_FLAG_KEY, remember ? "1" : "0");
				storageRemove(LEGACY_PASSWORD_KEY);
				if (remember) {
					saveRememberedEmail(email);
				} else {
					clearRememberedCredentials();
				}
			}
			return origCall.call(this, args, callback, url);
		};

		wrappedCall.__cxRememberMeWrapped = true;
		window.login.call = wrappedCall;
	}

	function install() {
		mountRememberMe();
		wrapLoginCall();
	}

	if (typeof window.$ === "function") {
		window.$(document).on("login_rendered", install);
	} else {
		document.addEventListener("login_rendered", install);
	}

	if (window.frappe && typeof window.frappe.ready === "function") {
		window.frappe.ready(install);
	} else if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", install);
	} else {
		install();
	}

	if (window.login && typeof window.login.call === "function") {
		install();
	}
})();
