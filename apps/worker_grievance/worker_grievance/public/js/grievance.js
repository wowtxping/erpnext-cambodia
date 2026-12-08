(() => {
	"use strict";

	const CONFIG = (() => {
		try {
			return JSON.parse(document.body.dataset.config || "{}");
		} catch (error) {
			return {};
		}
	})();

	const MAX_MB = Number(document.body.dataset.maxMb || CONFIG.maxAttachmentMb || 8);
	const MAX_FILES = Number(document.body.dataset.maxFiles || CONFIG.maxAttachments || 3);
	const CSRF = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";

	const I18N = {
		km: {
			brand: "ការរាយការណ៍អនាមិក",
			brandSub: "សម្រាប់កម្មករ · Worker Reporting",
			homeTitle: "សូមស្វាគមន៍",
			homeLead:
				"អ្នកអាចរាយការណ៍បញ្ហាការងារដោយសុវត្ថិភាព និងអនាមិក។ មិនត្រូវការចុះឈ្មោះ ឬផ្តល់ព័ត៌មានផ្ទាល់ខ្លួនទេ។",
			submitTitle: "ដាក់ពាក្យបណ្ដឹងថ្មី",
			submitSub: "រាយការណ៍ដោយមិនបង្ហាញឈ្មោះ",
			trackTitle: "ពិនិត្យបណ្ដឹង",
			trackSub: "មើលស្ថានភាព និងសារតប",
			policyTitle: "ការការពារអនាមិក និងការហាមឃាត់ការសងសឹក",
			policy1:
				"យើងមិនប្រមូលឈ្មោះ លេខកម្មករ លេខទូរស័ព្ទ អ៊ីមែល ទីតាំង ឬព័ត៌មានឧបករណ៍របស់អ្នកទេ។",
			policy2:
				"ការសងសឹក ការគំរាមកំហែង ឬការរើសអើងប្រឆាំងអ្នករាយការណ៍ ត្រូវបានហាមឃាត់យ៉ាងតឹងរ៉ឹង។",
			policy3:
				"ព័ត៌មានរបស់អ្នកត្រូវបានរក្សាជាការសម្ងាត់ និងអាចមើលឃើញតែដោយក្រុមការងារអនុលោមភាពប៉ុណ្ណោះ។",
			policy4: "លេខកូដសម្ងាត់របស់អ្នកនឹងបង្ហាញតែម្តងគត់។ សូមរក្សាទុកវាឱ្យបានល្អ។",
			back: "ត្រឡប់ក្រោយ",
			done: "រួចរាល់",
			home: "ទំព័រដើម",
			submitLead:
				"សូមពិពណ៌នាអំពីអ្វីដែលបានកើតឡើង។ សូមកុំសរសេរឈ្មោះ ឬព័ត៌មានផ្ទាល់ខ្លួនរបស់អ្នក។",
			category: "ប្រភេទបណ្ដឹង",
			content: "ខ្លឹមសារបណ្ដឹង",
			contentPlaceholder: "សូមពិពណ៌នាអំពីអ្វីដែលបានកើតឡើង ពេលណា និងកន្លែងណា…",
			photos: "រូបភាពភស្តុតាង (មិនចាំបាច់)",
			addPhoto: "បន្ថែមរូបភាព",
			submit: "ផ្ញើពាក្យបណ្ដឹង",
			submitHint:
				"ព័ត៌មានត្រូវបានផ្ញើដោយសម្ងាត់។ មានតែក្រុមការងារអនុលោមភាពទេដែលអាចមើលឃើញ។",
			successTitle: "បានផ្ញើដោយជោគជ័យ",
			successLead:
				"សូមរក្សាទុកលេខកូដខាងក្រោម។ អ្នកត្រូវការវាដើម្បីពិនិត្យបណ្ដឹង និងមើលសារតប។",
			grievanceNo: "លេខបណ្ដឹង",
			queryCode: "លេខកូដសម្ងាត់សម្រាប់ពិនិត្យ",
			copy: "ចម្លងលេខកូដ",
			copied: "បានចម្លង",
			copyFailed: "មិនអាចចម្លងបានទេ។ សូមចម្លងដោយដៃ។",
			codeWarn:
				"លេខកូដនេះបង្ហាញតែម្តងគត់។ ប្រសិនបើបាត់ អ្នកមិនអាចរកមកវិញបានទេ។ សូមចម្លង ឬសរសេរទុកឥឡូវនេះ។",
			savedConfirm: "ខ្ញុំបានរក្សាទុកលេខកូដនេះហើយ",
			checkMine: "ពិនិត្យបណ្ដឹងរបស់ខ្ញុំ",
			trackLead: "បញ្ចូលលេខកូដសម្ងាត់ដែលអ្នកបានទទួលនៅពេលផ្ញើបណ្ដឹង។",
			search: "ស្វែងរក",
			invalidCode: "លេខកូដមិនត្រឹមត្រូវ ឬរកមិនឃើញបណ្ដឹង។",
			rateLimited: "ព្យាយាមច្រើនដងពេក។ សូមរង់ចាំបន្តិច ហើយព្យាយាមម្តងទៀត។",
			networkError:
				"មិនអាចភ្ជាប់បានទេ។ សូមពិនិត្យការតភ្ជាប់អ៊ីនធឺណិត ហើយព្យាយាមម្តងទៀត។",
			contentRequired: "សូមសរសេរខ្លឹមសារបណ្ដឹង។",
			contentTooShort: "សូមសរសេរបន្ថែមបន្តិច។",
			tooManyFiles: "អាចភ្ជាប់បានអតិបរមា {n} រូបភាព។",
			fileTooLarge: "រូបភាពនីមួយៗត្រូវតែតូចជាង {mb} MB។",
			invalidFile: "សូមជ្រើសរើសរូបភាព JPEG, PNG ឬ WebP។",
			sending: "កំពុងផ្ញើ…",
			submitFailed: "មិនអាចផ្ញើបានទេ។ សូមព្យាយាមម្តងទៀត។",
			backToTrack: "ត្រឡប់ទៅការពិនិត្យ",
			received: "បានទទួល",
			closed: "បានបិទ",
			evidence: "រូបភាពភស្តុតាង",
			replies: "ការឆ្លើយតប",
			replyLabel: "សរសេរសារតប",
			replyPlaceholder: "បន្ថែមព័ត៌មាន ឬឆ្លើយតប…",
			send: "ផ្ញើសារ",
			noMessages: "មិនទាន់មានសារតបនៅឡើយទេ។",
			uncategorized: "មិនបានជ្រើសរើសប្រភេទ",
			fileHint: "អតិបរមា {n} រូបភាព · {mb} MB ក្នុងមួយរូប",
			replyHint: "សាររបស់អ្នកនឹងបង្ហាញដល់ក្រុមការងារអនុលោមភាពតែប៉ុណ្ណោះ។",
			msgReporter: "អ្នករាយការណ៍",
			msgCompliance: "ក្រុមការងារអនុលោមភាព",
			closedNote: "បណ្ដឹងនេះត្រូវបានបិទហើយ។ អ្នកមិនអាចផ្ញើសារបន្ថែមបានទេ។",
			downloadFailed: "មិនអាចទាញយកឯកសារបានទេ។",
			evidenceN: "ភស្តុតាង {n}",
			statusPending: "កំពុងរង់ចាំ",
			statusInvestigating: "កំពុងស៊ើបអង្កេត",
			statusResolved: "បានដោះស្រាយ",
			statusClosed: "បានបិទ",
			disabled: "សេវានេះមិនអាចប្រើប្រាស់បានជាបច្ចុប្បន្នទេ។ សូមព្យាយាមម្តងទៀតនៅពេលក្រោយ។",
			footerNote:
				"ព័ត៌មានរបស់អ្នកត្រូវបានរក្សាជាការសម្ងាត់ និងប្រើប្រាស់សម្រាប់ការស៊ើបអង្កេតប៉ុណ្ណោះ។",
			footerSub: "ប្រព័ន្ធនេះមិនប្រើឧបករណ៍តាមដានភាគីទីបីទេ។",
			trackPolicy: "លេខកូដមិនអាចរកមកវិញបានទេ។ សូមរក្សាទុកវាដោយសុវត្ថិភាព។",
			confirmLeave: "លេខកូដសម្ងាត់នឹងបាត់បង់។ តើអ្នកប្រាកដថាចង់ចាកចេញទេ?",
			remove: "ដកចេញ",
			loading: "កំពុងផ្ទុក…",
			fileCount: "បានជ្រើសរើស {n}/{max}",
		},
		en: {
			brand: "Anonymous Reporting",
			brandSub: "For workers · Worker Reporting",
			homeTitle: "Welcome",
			homeLead:
				"Report workplace problems safely and anonymously. No registration and no personal information are required.",
			submitTitle: "Submit a new report",
			submitSub: "Report without giving your name",
			trackTitle: "Check a report",
			trackSub: "View progress and replies",
			policyTitle: "Anonymity protection and no retaliation",
			policy1:
				"We do not collect your name, worker ID, phone number, email, location or device information.",
			policy2:
				"Retaliation, threats or discrimination against a reporter are strictly prohibited.",
			policy3:
				"Your information is kept confidential and can only be seen by the compliance team.",
			policy4: "Your secret code is shown only once. Please keep it safe.",
			back: "Back",
			done: "Done",
			home: "Home",
			submitLead:
				"Describe what happened. Do not write your name or any personal information.",
			category: "Report category",
			content: "Report details",
			contentPlaceholder: "Describe what happened, when and where…",
			photos: "Photo evidence (optional)",
			addPhoto: "Add photos",
			submit: "Submit report",
			submitHint:
				"Your report is sent confidentially. Only the compliance team can see it.",
			successTitle: "Report submitted",
			successLead:
				"Keep the code below. You need it to check your report and read replies.",
			grievanceNo: "Report number",
			queryCode: "Secret tracking code",
			copy: "Copy code",
			copied: "Copied",
			copyFailed: "Could not copy. Please copy it manually.",
			codeWarn:
				"This code is shown only once. If you lose it, it cannot be recovered. Copy or write it down now.",
			savedConfirm: "I have saved this code",
			checkMine: "Check my report",
			trackLead: "Enter the secret code you received when you submitted your report.",
			search: "Search",
			invalidCode: "The code is invalid or the report was not found.",
			rateLimited: "Too many attempts. Please wait a few minutes and try again.",
			networkError: "Cannot connect. Check your internet connection and try again.",
			contentRequired: "Please enter the report details.",
			contentTooShort: "Please write a little more.",
			tooManyFiles: "You can attach at most {n} photos.",
			fileTooLarge: "Each photo must be smaller than {mb} MB.",
			invalidFile: "Please choose a JPEG, PNG or WebP image.",
			sending: "Sending…",
			submitFailed: "Could not send. Please try again.",
			backToTrack: "Back to tracking",
			received: "Received",
			closed: "Closed",
			evidence: "Photo evidence",
			replies: "Replies",
			replyLabel: "Write a reply",
			replyPlaceholder: "Add information or reply…",
			send: "Send message",
			noMessages: "No messages yet.",
			uncategorized: "No category selected",
			fileHint: "Up to {n} photos · {mb} MB each",
			replyHint: "Your message is visible only to the compliance team.",
			msgReporter: "Reporter",
			msgCompliance: "Compliance team",
			closedNote: "This report is closed. You cannot send more messages.",
			downloadFailed: "Could not download the file.",
			evidenceN: "Evidence {n}",
			statusPending: "Pending",
			statusInvestigating: "Under investigation",
			statusResolved: "Resolved",
			statusClosed: "Closed",
			disabled: "This service is temporarily unavailable. Please try again later.",
			footerNote:
				"Your information is kept confidential and used only for investigation.",
			footerSub: "This system does not use third-party tracking.",
			trackPolicy: "The code cannot be recovered. Please keep it safe.",
			confirmLeave: "The secret code will be lost. Are you sure you want to leave?",
			remove: "Remove",
			loading: "Loading…",
			fileCount: "Selected {n}/{max}",
		},
	};

	const STATUS_LABEL_KEYS = {
		待处理: "statusPending",
		调查中: "statusInvestigating",
		已解决: "statusResolved",
		已关闭: "statusClosed",
	};

	const state = {
		lang: "km",
		view: "home",
		code: "",
		grievanceId: "",
		detail: null,
		codeSaved: false,
		files: [],
		replyFiles: [],
	};

	const $ = (selector) => document.querySelector(selector);
	const $$ = (selector) => Array.from(document.querySelectorAll(selector));

	function t(key, vars) {
		const table = I18N[state.lang] || I18N.km;
		let text = table[key] || I18N.km[key] || key;
		for (const [name, value] of Object.entries(vars || {})) {
			text = text.split(`{${name}}`).join(String(value));
		}
		return text;
	}

	function safeStorageGet(key) {
		try {
			return window.localStorage.getItem(key);
		} catch (error) {
			return null;
		}
	}

	function safeStorageSet(key, value) {
		try {
			window.localStorage.setItem(key, value);
		} catch (error) {
			/* private browsing: language preference is optional */
		}
	}

	function normalizeCode(raw) {
		return String(raw || "")
			.toUpperCase()
			.replace(/[^A-Z0-9]/g, "")
			.replace(/O/g, "0")
			.replace(/[IL]/g, "1");
	}

	function formatCode(raw) {
		const code = normalizeCode(raw);
		return code.replace(/(.{4})/g, "$1-").replace(/-$/, "");
	}

	function formatDateTime(value) {
		if (!value) return "—";
		const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
		if (!match) return String(value);
		return `${match[3]}/${match[2]}/${match[1]} ${match[4]}:${match[5]}`;
	}

	function formatDate(value) {
		if (!value) return "—";
		const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/);
		if (!match) return String(value);
		return `${match[3]}/${match[2]}/${match[1]}`;
	}

	function formatBytes(bytes) {
		const size = Number(bytes || 0);
		if (size < 1024) return `${size} B`;
		if (size < 1024 * 1024) return `${Math.round(size / 1024)} KB`;
		return `${(size / (1024 * 1024)).toFixed(1)} MB`;
	}

	function statusLabel(value) {
		const key = STATUS_LABEL_KEYS[value];
		return key ? t(key) : value || "—";
	}

	function categoryLabel(value) {
		const found = (CONFIG.categories || []).find((item) => item.value === value);
		if (!found) return t("uncategorized");
		return found[state.lang] || found.en || value;
	}

	function show(view) {
		state.view = view;
		$$(".wg-view").forEach((section) => {
			section.hidden = section.dataset.view !== view;
		});
		window.scrollTo(0, 0);
	}

	function showError(element, message) {
		if (!element) return;
		element.textContent = message;
		element.hidden = false;
	}

	function clearError(element) {
		if (!element) return;
		element.textContent = "";
		element.hidden = true;
	}

	class ApiError extends Error {
		constructor(kind, status, detail) {
			super(kind);
			this.kind = kind;
			this.status = status;
			this.detail = detail || "";
		}
	}

	function serverMessage(data) {
		if (!data) return "";
		try {
			const messages = JSON.parse(data._server_messages || "[]");
			return messages
				.map((item) => {
					try {
						return JSON.parse(item).message || "";
					} catch (error) {
						return item;
					}
				})
				.filter(Boolean)
				.map(stripHtml)
				.join(" ");
		} catch (error) {
			return "";
		}
	}

	function stripHtml(value) {
		const node = document.createElement("div");
		node.innerHTML = String(value || "");
		return node.textContent || "";
	}

	async function api(method, args) {
		const headers = { "Content-Type": "application/json", Accept: "application/json" };
		if (CSRF) headers["X-Frappe-CSRF-Token"] = CSRF;

		let response;
		try {
			response = await fetch(`/api/method/worker_grievance.api.${method}`, {
				method: "POST",
				headers,
				credentials: "same-origin",
				body: JSON.stringify(args || {}),
			});
		} catch (error) {
			throw new ApiError("network", 0);
		}

		let data = null;
		try {
			data = await response.json();
		} catch (error) {
			data = null;
		}

		if (response.status === 429) throw new ApiError("rate", 429);
		if (!response.ok || (data && data.exc_type)) {
			const detail = serverMessage(data);
			if (response.status === 403 || response.status === 417) {
				throw new ApiError("invalid", response.status, detail);
			}
			throw new ApiError("server", response.status, detail);
		}
		return data ? data.message : null;
	}

	async function downloadFile(file) {
		const fileId = typeof file === "string" ? file : file && file.id;
		const fileName = (file && typeof file === "object" && file.name) || "evidence";
		const headers = { "Content-Type": "application/json" };
		if (CSRF) headers["X-Frappe-CSRF-Token"] = CSRF;
		try {
			const response = await fetch("/api/method/worker_grievance.api.download_attachment", {
				method: "POST",
				headers,
				credentials: "same-origin",
				body: JSON.stringify({
					code: state.code,
					grievance_id: state.grievanceId,
					file_id: fileId,
				}),
			});
			if (!response.ok) throw new Error("download failed");
			const blob = await response.blob();
			const url = URL.createObjectURL(blob);
			const link = document.createElement("a");
			link.href = url;
			link.download = fileName;
			document.body.appendChild(link);
			link.click();
			link.remove();
			window.setTimeout(() => URL.revokeObjectURL(url), 10000);
		} catch (error) {
			window.alert(t("downloadFailed"));
		}
	}

	function copyText(text) {
		if (navigator.clipboard && window.isSecureContext) {
			return navigator.clipboard.writeText(text);
		}
		return new Promise((resolve, reject) => {
			const area = document.createElement("textarea");
			area.value = text;
			area.setAttribute("readonly", "");
			area.style.position = "fixed";
			area.style.opacity = "0";
			document.body.appendChild(area);
			area.select();
			let ok = false;
			try {
				ok = document.execCommand("copy");
			} catch (error) {
				ok = false;
			}
			area.remove();
			ok ? resolve() : reject(new Error("copy failed"));
		});
	}

	function applyLanguage() {
		document.documentElement.lang = state.lang;
		$$("[data-i18n]").forEach((node) => {
			node.textContent = t(node.dataset.i18n);
		});
		$$("[data-i18n-placeholder]").forEach((node) => {
			node.placeholder = t(node.dataset.i18nPlaceholder);
		});
		$$("[data-set-lang]").forEach((button) => {
			button.classList.toggle("is-active", button.dataset.setLang === state.lang);
		});
		renderCategoryOptions();
		updateFileHints();
		if (state.detail) renderDetail(state.detail);
	}

	function setLanguage(lang) {
		state.lang = lang === "en" ? "en" : "km";
		safeStorageSet("wg_lang", state.lang);
		applyLanguage();
	}

	function renderCategoryOptions() {
		const select = $("#wg-category");
		if (!select) return;
		const previous = select.value;
		select.textContent = "";
		const none = document.createElement("option");
		none.value = "";
		none.textContent = `— ${t("uncategorized")} —`;
		select.appendChild(none);
		for (const category of CONFIG.categories || []) {
			const option = document.createElement("option");
			option.value = category.value;
			option.textContent = category[state.lang] || category.en || category.value;
			select.appendChild(option);
		}
		select.value = previous || "";
	}

	function updateFileHints() {
		const hint = t("fileHint", { n: MAX_FILES, mb: MAX_MB });
		const submitHint = $("#wg-file-hint");
		const replyHint = $("#wg-reply-file-hint");
		if (submitHint) {
			submitHint.textContent =
				state.files.length > 0
					? `${hint} · ${t("fileCount", { n: state.files.length, max: MAX_FILES })}`
					: hint;
		}
		if (replyHint) {
			replyHint.textContent =
				state.replyFiles.length > 0
					? `${hint} · ${t("fileCount", { n: state.replyFiles.length, max: MAX_FILES })}`
					: hint;
		}
	}

	function renderPreviews(container, items, onChange) {
		container.textContent = "";
		items.forEach((item, index) => {
			const wrap = document.createElement("div");
			wrap.className = "wg-thumb";
			const image = document.createElement("img");
			image.src = item.url;
			image.alt = "";
			const remove = document.createElement("button");
			remove.type = "button";
			remove.textContent = "×";
			remove.setAttribute("aria-label", t("remove"));
			remove.addEventListener("click", () => {
				URL.revokeObjectURL(item.url);
				items.splice(index, 1);
				onChange();
			});
			wrap.appendChild(image);
			wrap.appendChild(remove);
			container.appendChild(wrap);
		});
	}

	function validImage(file) {
		const type = (file.type || "").toLowerCase();
		const name = (file.name || "").toLowerCase();
		if (["image/jpeg", "image/png", "image/webp"].includes(type)) return true;
		return /\.(jpe?g|png|webp)$/.test(name);
	}

	function addFiles(fileList, target) {
		const items = target === "submit" ? state.files : state.replyFiles;
		const preview = target === "submit" ? $("#wg-previews") : $("#wg-reply-previews");
		const error = target === "submit" ? $("#wg-submit-error") : $("#wg-reply-error");

		for (const file of Array.from(fileList || [])) {
			if (items.length >= MAX_FILES) {
				showError(error, t("tooManyFiles", { n: MAX_FILES }));
				break;
			}
			if (!validImage(file)) {
				showError(error, t("invalidFile"));
				continue;
			}
			if (file.size > MAX_MB * 1024 * 1024) {
				showError(error, t("fileTooLarge", { mb: MAX_MB }));
				continue;
			}
			items.push({ file, url: URL.createObjectURL(file) });
		}

		const rerender = () => {
			renderPreviews(preview, items, rerender);
			updateFileHints();
		};
		rerender();
	}

	function fileToPayload(file) {
		return new Promise((resolve, reject) => {
			const reader = new FileReader();
			reader.onload = () => {
				const result = String(reader.result || "");
				const comma = result.indexOf(",");
				resolve({ name: file.name, data: comma >= 0 ? result.slice(comma + 1) : result });
			};
			reader.onerror = reject;
			reader.readAsDataURL(file);
		});
	}

	function clearFiles(target) {
		const items = target === "submit" ? state.files : state.replyFiles;
		items.forEach((item) => URL.revokeObjectURL(item.url));
		items.length = 0;
		const preview = target === "submit" ? $("#wg-previews") : $("#wg-reply-previews");
		if (preview) preview.textContent = "";
		const input = target === "submit" ? $("#wg-files") : $("#wg-reply-files");
		if (input) input.value = "";
		updateFileHints();
	}

	function setBusy(button, busy, idleKey, busyKey) {
		button.disabled = busy;
		const label = button.querySelector("[data-i18n]") || button;
		label.textContent = t(busy ? busyKey : idleKey);
	}

	function renderTimeline(status) {
		const container = $("#wg-timeline");
		container.textContent = "";
		const order = (CONFIG.statuses || []).map((item) => item.value);
		const current = Math.max(0, order.indexOf(status));
		order.forEach((value, index) => {
			const step = document.createElement("div");
			step.className = "wg-step" + (index <= current ? " is-done" : "");
			step.textContent = statusLabel(value);
			container.appendChild(step);
		});
	}

	function renderEvidence(container, files) {
		container.textContent = "";
		(files || []).forEach((file, index) => {
			const button = document.createElement("button");
			button.type = "button";
			button.className = "wg-file-chip";
			const label = document.createElement("span");
			label.textContent = t("evidenceN", { n: index + 1 });
			const size = document.createElement("small");
			size.textContent = formatBytes(file.size);
			button.appendChild(label);
			button.appendChild(size);
			button.addEventListener("click", () => downloadFile(file));
			container.appendChild(button);
		});
	}

	function renderMessages(messages) {
		const container = $("#wg-d-messages");
		container.textContent = "";
		if (!messages || !messages.length) {
			const empty = document.createElement("p");
			empty.className = "wg-hint";
			empty.textContent = t("noMessages");
			container.appendChild(empty);
			return;
		}

		for (const message of messages) {
			const worker = message.direction === "举报人";
			const bubble = document.createElement("div");
			bubble.className = `wg-msg ${worker ? "wg-msg-worker" : "wg-msg-compliance"}`;

			const head = document.createElement("div");
			head.className = "wg-msg-head";
			const who = document.createElement("span");
			who.textContent = worker ? t("msgReporter") : t("msgCompliance");
			const when = document.createElement("span");
			when.textContent = formatDateTime(message.sent_on);
			head.appendChild(who);
			head.appendChild(when);

			const body = document.createElement("div");
			body.className = "wg-msg-body";
			body.textContent = message.content || "";

			bubble.appendChild(head);
			bubble.appendChild(body);

			if (message.evidence && message.evidence.length) {
				const files = document.createElement("div");
				files.className = "wg-msg-files";
				message.evidence.forEach((file, index) => {
					const link = document.createElement("button");
					link.type = "button";
					link.textContent = `${t("evidenceN", { n: index + 1 })} · ${formatBytes(file.size)}`;
					link.addEventListener("click", () => downloadFile(file));
					files.appendChild(link);
				});
				bubble.appendChild(files);
			}

			container.appendChild(bubble);
		}
	}

	function renderDetail(detail) {
		state.detail = detail;
		state.grievanceId = detail.id;
		$("#wg-d-id").textContent = detail.id;
		const status = $("#wg-d-status");
		status.textContent = statusLabel(detail.status);
		status.dataset.status = detail.status;
		renderTimeline(detail.status);

		$("#wg-d-category").textContent = detail.category
			? categoryLabel(detail.category)
			: t("uncategorized");
		$("#wg-d-received").textContent = formatDateTime(detail.received_on);
		$("#wg-d-content").textContent = detail.content || "";

		const closedWrap = $("#wg-d-closed-wrap");
		const closed = $("#wg-d-closed");
		closed.textContent = formatDate(detail.closed_on);
		closedWrap.hidden = !detail.closed_on;

		renderEvidence($("#wg-d-evidence"), detail.evidence || []);
		renderMessages(detail.messages || []);

		const closedNote = $("#wg-reply-form");
		const note = $("#wg-d-closed-note");
		closedNote.hidden = detail.status === "已关闭";
		if (note) {
			note.hidden = detail.status !== "已关闭";
			note.textContent = detail.status === "已关闭" ? t("closedNote") : "";
		}
		clearError($("#wg-reply-error"));
		if (!closedNote.hidden) {
			$("#wg-reply-content").placeholder = t("replyPlaceholder");
		}
	}

	async function loadDetail(rawCode) {
		const trackError = $("#wg-track-error");
		const successError = $("#wg-success-error");
		const error = state.view === "success" ? successError : trackError;
		clearError(trackError);
		clearError(successError);
		const code = normalizeCode(rawCode);
		if (code.length !== 12) {
			showError(error, t("invalidCode"));
			return;
		}
		const button = state.view === "success" ? $("#wg-go-track") : $("#wg-track-btn");
		const idleKey = state.view === "success" ? "checkMine" : "search";
		setBusy(button, true, idleKey, "loading");
		try {
			const detail = await api("track_grievance", { code });
			state.code = code;
			state.codeSaved = true;
			renderDetail(detail);
			show("detail");
		} catch (failure) {
			if (failure.kind === "rate") showError(error, t("rateLimited"));
			else if (failure.kind === "invalid") showError(error, t("invalidCode"));
			else showError(error, t("networkError"));
		} finally {
			setBusy(button, false, idleKey, "loading");
		}
	}

	function showSuccess(result) {
		state.grievanceId = result.grievance_id || "";
		state.code = normalizeCode(result.query_code || "");
		state.codeSaved = false;
		clearError($("#wg-success-error"));
		$("#wg-grievance-id").textContent = state.grievanceId;
		$("#wg-query-code").textContent = formatCode(state.code);
		$("#wg-saved").checked = false;
		$("#wg-go-track").disabled = true;
		$("#wg-copy").classList.remove("is-copied");
		$("#wg-copy").querySelector("[data-i18n]").textContent = t("copy");
		show("success");
	}

	function initNavigation() {
		$$("[data-go]").forEach((button) => {
			button.addEventListener("click", () => {
				const target = button.dataset.go;
				if (target === "home" && state.view === "success" && state.code && !state.codeSaved) {
					if (!window.confirm(t("confirmLeave"))) return;
					state.code = "";
				}
				if (target === "detail" && !state.detail) return;
				show(target);
				if (target === "submit") {
					clearError($("#wg-submit-error"));
				}
				if (target === "track") {
					clearError($("#wg-track-error"));
					$("#wg-code-input").focus();
				}
			});
		});

		$$("[data-set-lang]").forEach((button) => {
			button.addEventListener("click", () => setLanguage(button.dataset.setLang));
		});
	}

	function initSubmit() {
		const form = $("#wg-submit-form");
		const content = $("#wg-content");
		const counter = $("#wg-count");
		const error = $("#wg-submit-error");

		content.addEventListener("input", () => {
			counter.textContent = String(content.value.length);
		});

		$("#wg-files").addEventListener("change", (event) => {
			addFiles(event.target.files, "submit");
			event.target.value = "";
		});

		form.addEventListener("submit", async (event) => {
			event.preventDefault();
			clearError(error);
			const value = content.value.trim();
			if (!value) {
				showError(error, t("contentRequired"));
				content.focus();
				return;
			}
			if (value.length < 2) {
				showError(error, t("contentTooShort"));
				return;
			}

			const button = $("#wg-submit-btn");
			setBusy(button, true, "submit", "sending");
			try {
				const attachments = await Promise.all(state.files.map((item) => fileToPayload(item.file)));
				const result = await api("submit_grievance", {
					category: $("#wg-category").value,
					content: value,
					attachments,
				});
				content.value = "";
				counter.textContent = "0";
				clearFiles("submit");
				$("#wg-category").value = "";
				showSuccess(result);
			} catch (failure) {
				if (failure.kind === "rate") showError(error, t("rateLimited"));
				else if (failure.kind === "network") showError(error, t("networkError"));
				else showError(error, t("submitFailed"));
			} finally {
				setBusy(button, false, "submit", "sending");
			}
		});

		$("#wg-copy").addEventListener("click", async () => {
			const button = $("#wg-copy");
			const successError = $("#wg-success-error");
			clearError(successError);
			try {
				await copyText(formatCode(state.code));
				button.classList.add("is-copied");
				button.querySelector("[data-i18n]").textContent = t("copied");
				window.setTimeout(() => {
					button.classList.remove("is-copied");
					button.querySelector("[data-i18n]").textContent = t("copy");
				}, 2500);
			} catch (failure) {
				showError(successError, t("copyFailed"));
			}
		});

		$("#wg-saved").addEventListener("change", (event) => {
			state.codeSaved = Boolean(event.target.checked);
			$("#wg-go-track").disabled = !state.codeSaved;
		});

		$("#wg-go-track").addEventListener("click", () => {
			$("#wg-code-input").value = formatCode(state.code);
			loadDetail(state.code);
		});
	}

	function initTrack() {
		const form = $("#wg-track-form");
		const input = $("#wg-code-input");
		form.addEventListener("submit", (event) => {
			event.preventDefault();
			loadDetail(input.value);
		});
		input.addEventListener("input", () => {
			const caretAtEnd = input.selectionStart === input.value.length;
			const formatted = formatCode(input.value);
			if (formatted !== input.value) {
				input.value = formatted;
				if (caretAtEnd) input.setSelectionRange(formatted.length, formatted.length);
			}
		});
	}

	function initReply() {
		const form = $("#wg-reply-form");
		const content = $("#wg-reply-content");
		const error = $("#wg-reply-error");

		$("#wg-reply-files").addEventListener("change", (event) => {
			addFiles(event.target.files, "reply");
			event.target.value = "";
		});

		form.addEventListener("submit", async (event) => {
			event.preventDefault();
			clearError(error);
			if (!state.detail) return;
			if (state.detail.status === "已关闭") {
				showError(error, t("closedNote"));
				return;
			}
			const value = content.value.trim();
			if (!value) {
				showError(error, t("contentRequired"));
				content.focus();
				return;
			}

			const button = $("#wg-reply-btn");
			setBusy(button, true, "send", "sending");
			try {
				const attachments = await Promise.all(
					state.replyFiles.map((item) => fileToPayload(item.file))
				);
				const result = await api("post_worker_message", {
					code: state.code,
					grievance_id: state.grievanceId,
					content: value,
					attachments,
				});
				state.detail.messages = state.detail.messages || [];
				state.detail.messages.push(result.message);
				content.value = "";
				clearFiles("reply");
				renderMessages(state.detail.messages);
				$("#wg-d-messages").scrollIntoView({ behavior: "smooth", block: "nearest" });
			} catch (failure) {
				if (failure.kind === "rate") showError(error, t("rateLimited"));
				else if (failure.kind === "network") showError(error, t("networkError"));
				else if (failure.kind === "invalid" && failure.detail) showError(error, failure.detail);
				else showError(error, t("networkError"));
			} finally {
				setBusy(button, false, "send", "sending");
			}
		});
	}

	function initAccessibility() {
		$$(".wg-file").forEach((label) => {
			label.tabIndex = 0;
			label.setAttribute("role", "button");
			label.addEventListener("keydown", (event) => {
				if (event.key === "Enter" || event.key === " ") {
					event.preventDefault();
					const input = label.querySelector("input");
					if (input) input.click();
				}
			});
		});
	}

	function init() {
		const stored = safeStorageGet("wg_lang");
		state.lang = stored === "en" ? "en" : "km";

		if (CONFIG.enabled === false) {
			$("#wg-disabled").hidden = false;
			$$("[data-go='submit'], [data-go='track']").forEach((button) => {
				button.disabled = true;
			});
		}

		initNavigation();
		initSubmit();
		initTrack();
		initReply();
		initAccessibility();
		applyLanguage();
		updateFileHints();

		window.addEventListener("beforeunload", (event) => {
			if (state.code && !state.codeSaved) {
				event.preventDefault();
				event.returnValue = "";
			}
		});
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", init);
	} else {
		init();
	}
})();
