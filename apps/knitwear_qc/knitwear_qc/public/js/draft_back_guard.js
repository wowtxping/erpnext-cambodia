/* Guard mobile/browser Back button on unsaved document forms; allow direct Back once saved. */
(function () {
	if (typeof window === "undefined" || window.__knitwearDraftBackGuardInstalled) return;
	window.__knitwearDraftBackGuardInstalled = true;

	const DEFAULT_COPY = {
		title: "确认退出当前单据？ / Leave Unsaved Form?",
		message:
			"当前单据尚有<b>未保存的内容</b>，直接退出将丢失未保存修改。请问要继续填写还是退出？" +
			"<div style='margin-top:6px;color:#6b7280;font-size:13px;'>" +
			"This document has unsaved changes. Would you like to continue or exit?" +
			"</div>",
		continueLabel: "继续填写 Continue",
		exitLabel: "退出 Exit",
	};

	const DOCTYPE_COPIES = {
		"Quality Inspection": {
			title: "确认退出验货？ / Leave Inspection?",
			message:
				"当前质检单尚有<b>未保存的内容</b>，直接退出将丢失未保存修改。请问要继续验货还是退出？" +
				"<div style='margin-top:6px;color:#6b7280;font-size:13px;'>" +
				"This quality inspection has unsaved changes. Would you like to continue or exit?" +
				"</div>",
			continueLabel: "继续填写 Continue",
			exitLabel: "退出 Exit",
		},
		"Style Piece Rate Approval": {
			title: "确认退出单价审批？ / Leave Rate Approval?",
			message:
				"当前计件单价审批单尚有<b>未保存的内容</b>，直接退出将丢失未保存修改。请问要继续填写还是退出？" +
				"<div style='margin-top:6px;color:#6b7280;font-size:13px;'>" +
				"This piece-rate approval has unsaved changes. Would you like to continue or exit?" +
				"</div>",
			continueLabel: "继续填写 Continue",
			exitLabel: "退出 Exit",
		},
	};

	const guardState = {
		active: false,
		routeKey: null,
		doctype: null,
		copy: null,
		dialog: null,
		bypassNextPop: false,
		sentinelRouteKey: null,
		sentinelDoctype: null,
	};

	function toInt(val) {
		return typeof cint === "function" ? cint(val) : parseInt(val || 0, 10) || 0;
	}

	function getCopy(doctype) {
		return DOCTYPE_COPIES[doctype] || DEFAULT_COPY;
	}

	function isFormUnsaved(frm) {
		if (!frm || !frm.doc || !frm.doctype) return false;
		if (frm.meta && frm.meta.in_dialog) return false;
		if (frm.in_form === false) return false;
		if (typeof frm.is_form_builder === "function" && frm.is_form_builder()) return false;
		if (toInt(frm.doc.docstatus) === 2) return false;

		const isNew =
			typeof frm.is_new === "function" ? Boolean(frm.is_new()) : Boolean(frm.doc.__islocal);
		const isDirty =
			typeof frm.is_dirty === "function" ? Boolean(frm.is_dirty()) : Boolean(frm.doc.__unsaved);
		return isNew || isDirty;
	}

	function shouldGuard(frm) {
		if (!isFormUnsaved(frm)) return false;
		if (frm.doctype === "Style Piece Rate Approval" && toInt(frm.doc.docstatus) === 0) {
			const state = (frm.doc.workflow_state || "草稿").trim();
			return state === "草稿" || state === "已退回";
		}
		return true;
	}

	function isActiveFormRoute(frm) {
		if (window.cur_frm && frm && window.cur_frm !== frm) return false;
		if (window.frappe && typeof frappe.get_route === "function") {
			const route = frappe.get_route();
			if (Array.isArray(route) && route.length && route[0] !== "Form") return false;
		}
		return true;
	}

	function currentRouteKey() {
		return window.frappe && frappe.get_route_str ? frappe.get_route_str() : window.location.pathname;
	}

	function hasSentinelFor(routeKey) {
		return Boolean(
			routeKey &&
				(guardState.sentinelRouteKey === routeKey ||
					(window.history &&
						window.history.state &&
						window.history.state.__cx_back_guard === routeKey))
		);
	}

	function pushSentinel(routeKey, doctype) {
		if (!routeKey || !window.history || !window.history.pushState) return;
		if (window.history.state && window.history.state.__cx_back_guard === routeKey) {
			guardState.sentinelRouteKey = routeKey;
			guardState.sentinelDoctype = doctype || guardState.sentinelDoctype;
			return;
		}
		try {
			const nextState = Object.assign({}, window.history.state || {}, {
				__cx_back_guard: routeKey,
			});
			if (guardState.sentinelRouteKey === routeKey && window.history.replaceState) {
				// Reuse the existing sentinel slot across edit -> save -> edit cycles.
				window.history.replaceState(nextState, "", window.location.href);
			} else {
				window.history.pushState(nextState, "", window.location.href);
				guardState.sentinelRouteKey = routeKey;
			}
			guardState.sentinelDoctype = doctype || guardState.sentinelDoctype;
		} catch (_err) {
			// Ignore history API restrictions in embedded frames.
		}
	}

	function disarm(opts) {
		const keepSentinel = Boolean(opts && opts.keepSentinel);
		guardState.active = false;
		guardState.routeKey = null;
		guardState.doctype = null;
		guardState.copy = null;
		if (!keepSentinel) {
			guardState.sentinelRouteKey = null;
			guardState.sentinelDoctype = null;
		}
		if (guardState.dialog) {
			try {
				guardState.dialog.hide();
			} catch (_err) {
				// Ignore already-closed dialog.
			}
			guardState.dialog = null;
		}
	}

	function exitDirectly(doctype) {
		const hasPreviousRoute =
			window.frappe && Array.isArray(frappe.route_history) && frappe.route_history.length > 1;
		if (hasPreviousRoute && window.history && window.history.back) {
			window.history.back();
		} else if (window.frappe && frappe.set_route && doctype) {
			frappe.set_route("List", doctype);
		} else if (window.history && window.history.back) {
			window.history.back();
		}
	}

	function exitGuardedForm(doctype, routeKey) {
		const targetDoctype = doctype;
		const hadSentinel = hasSentinelFor(routeKey);
		disarm({ keepSentinel: false });
		const hasPreviousRoute =
			window.frappe && Array.isArray(frappe.route_history) && frappe.route_history.length > 1;
		if (hasPreviousRoute) {
			const stepsBack = hadSentinel ? -2 : -1;
			guardState.bypassNextPop = true;
			window.history.go(stepsBack);
			setTimeout(() => {
				guardState.bypassNextPop = false;
			}, 600);
		} else if (window.frappe && frappe.set_route && targetDoctype) {
			frappe.set_route("List", targetDoctype);
		}
	}

	function showConfirmDialog() {
		if (!guardState.active || !guardState.copy) return;
		if (guardState.dialog) return;

		const copy = guardState.copy;
		const routeKey = guardState.routeKey;
		const doctype = guardState.doctype;

		if (!window.frappe || !frappe.ui || !frappe.ui.Dialog) {
			if (window.confirm(copy.title)) {
				pushSentinel(routeKey, doctype);
			} else {
				exitGuardedForm(doctype, routeKey);
			}
			return;
		}

		const dlg = new frappe.ui.Dialog({
			title: copy.title,
			fields: [
				{
					fieldtype: "HTML",
					fieldname: "msg_html",
					options: `<div style="font-size:15px;line-height:1.6;padding:4px 0 8px;">${copy.message}</div>`,
				},
			],
			primary_action_label: copy.continueLabel,
			primary_action() {
				guardState.dialog = null;
				dlg.hide();
				pushSentinel(routeKey, doctype);
			},
			secondary_action_label: copy.exitLabel,
			secondary_action() {
				exitGuardedForm(doctype, routeKey);
			},
		});

		dlg.onhide = () => {
			if (guardState.dialog === dlg) {
				guardState.dialog = null;
				if (guardState.active) {
					pushSentinel(routeKey, doctype);
				}
			}
		};

		guardState.dialog = dlg;
		dlg.show();

		// Make exit button visually distinct and touch-friendly on mobile.
		const $sec = dlg.get_secondary_btn && dlg.get_secondary_btn();
		if ($sec && $sec.length) {
			$sec.removeClass("btn-secondary").addClass("btn-danger");
		}
		dlg.$wrapper.find(".modal-footer .btn").css({
			"min-height": "44px",
			"font-size": "14px",
			"font-weight": "600",
		});
	}

	function isSavedTransitionFromNewSentinel(routeKey, doctype, isNewDoc) {
		if (!guardState.sentinelRouteKey || !guardState.sentinelDoctype) return false;
		const dt = doctype || guardState.sentinelDoctype;
		if (guardState.sentinelDoctype !== dt) return false;
		const newPrefix = `Form/${dt}/new-`;
		const formPrefix = `Form/${dt}/`;
		return (
			guardState.sentinelRouteKey.startsWith(newPrefix) &&
			Boolean(routeKey) &&
			routeKey.startsWith(formPrefix) &&
			!routeKey.startsWith(newPrefix) &&
			!isNewDoc
		);
	}

	function sync(frm) {
		if (!frm || !frm.doctype) return;
		if (!isActiveFormRoute(frm)) return;

		const routeKey = currentRouteKey();
		const isNewDoc =
			typeof frm.is_new === "function" ? Boolean(frm.is_new()) : Boolean(frm.doc && frm.doc.__islocal);
		const keepNewSentinel = isSavedTransitionFromNewSentinel(routeKey, frm.doctype, isNewDoc);
		if (guardState.sentinelRouteKey && guardState.sentinelRouteKey !== routeKey && !keepNewSentinel) {
			guardState.sentinelRouteKey = null;
			guardState.sentinelDoctype = null;
		}

		if (!shouldGuard(frm)) {
			if (guardState.active && (guardState.routeKey === routeKey || keepNewSentinel)) {
				disarm({ keepSentinel: keepNewSentinel || hasSentinelFor(routeKey) });
			} else if (guardState.active) {
				disarm({ keepSentinel: false });
			}
			return;
		}

		guardState.active = true;
		guardState.routeKey = routeKey;
		guardState.doctype = frm.doctype;
		guardState.copy = getCopy(frm.doctype);
		guardState.bypassNextPop = false;
		pushSentinel(routeKey, frm.doctype);
	}

	window.addEventListener(
		"popstate",
		function (e) {
			if (guardState.bypassNextPop) {
				guardState.bypassNextPop = false;
				return;
			}

			const routeKey = currentRouteKey();
			if (!guardState.active) {
				if (guardState.sentinelRouteKey && routeKey === guardState.sentinelRouteKey) {
					const fallbackDoctype = guardState.sentinelDoctype;
					guardState.sentinelRouteKey = null;
					guardState.sentinelDoctype = null;
					e.stopImmediatePropagation();
					e.preventDefault();
					exitDirectly(fallbackDoctype);
				}
				return;
			}

			if (!guardState.routeKey || routeKey !== guardState.routeKey) {
				disarm({ keepSentinel: false });
				return;
			}

			// The browser just popped our sentinel entry.
			guardState.sentinelRouteKey = null;

			const activeFrm = window.cur_frm;
			if (activeFrm && activeFrm.doctype === guardState.doctype && !shouldGuard(activeFrm)) {
				const fallbackDoctype = guardState.doctype;
				disarm({ keepSentinel: false });
				e.stopImmediatePropagation();
				e.preventDefault();
				exitDirectly(fallbackDoctype);
				return;
			}

			e.stopImmediatePropagation();
			e.preventDefault();
			pushSentinel(guardState.routeKey, guardState.doctype);
			showConfirmDialog();
		},
		true
	);

	// Re-push sentinel on first user gesture inside the form so mobile Chrome History Intervention cannot skip it.
	["pointerdown", "touchstart", "keydown"].forEach((evName) => {
		document.addEventListener(
			evName,
			() => {
				if (guardState.active && guardState.routeKey && currentRouteKey() === guardState.routeKey) {
					pushSentinel(guardState.routeKey, guardState.doctype);
				}
			},
			{ passive: true, capture: true }
		);
	});

	if (window.$) {
		$(document).on("page-change", () => {
			const routeKey = currentRouteKey();
			const keepNewSentinel = isSavedTransitionFromNewSentinel(routeKey, guardState.sentinelDoctype, false);
			if (
				(guardState.active && routeKey !== guardState.routeKey && !keepNewSentinel) ||
				(guardState.sentinelRouteKey && routeKey !== guardState.sentinelRouteKey && !keepNewSentinel)
			) {
				disarm({ keepSentinel: false });
			}
		});
		$(document).on("form-refresh", (_e, frm) => {
			sync(frm);
		});
		$(document).on("dirty", () => {
			if (window.cur_frm) sync(window.cur_frm);
		});
		$(document).on("save", (_e, doc) => {
			if (
				window.cur_frm &&
				(!doc || (window.cur_frm.doctype === doc.doctype && window.cur_frm.docname === doc.name))
			) {
				sync(window.cur_frm);
			}
		});
	}

	window.knitwearDraftBackGuard = { sync, disarm, shouldGuard };

	if (window.frappe && frappe.ui && frappe.ui.form) {
		Object.keys(DOCTYPE_COPIES).forEach((dt) => {
			frappe.ui.form.on(dt, {
				refresh(frm) {
					sync(frm);
				},
				after_save(frm) {
					sync(frm);
				},
			});
		});
	}
})();
