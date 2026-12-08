(function () {
	"use strict";

	function measurement_call(method, args) {
		return frappe.xcall("garment_measurement.api." + method, args);
	}

	function text_element(tag, text, class_name) {
		const element = document.createElement(tag);
		element.textContent = text;
		if (class_name) element.className = class_name;
		return element;
	}

	function ensure_entry_style() {
		if (document.getElementById("measurement-entry-style")) return;
		const style = document.createElement("style");
		style.id = "measurement-entry-style";
		style.textContent = `
			.measurement-reading-grid { display: grid; gap: 6px; }
			.measurement-reading-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(92px, 34%) minmax(65px, 23%); align-items: center; gap: 8px; margin: 0; }
			.measurement-reading-row span { overflow-wrap: anywhere; }
			.measurement-reading-row strong, .measurement-reading-row small { display: block; }
			.measurement-reading-grid input { min-width: 0; font-size: 16px; padding-inline: 6px; }
			.measurement-entry-dialog .modal-dialog { margin-block: 8px; }
			.measurement-entry-dialog .modal-content { max-height: calc(var(--measurement-viewport, 100dvh) - 16px); }
			.measurement-entry-dialog .modal-body { overflow-y: auto; padding-block: 8px; min-height: 0; }
			.measurement-entry-dialog .modal-header, .measurement-entry-dialog .modal-footer { padding-block: 8px; flex-shrink: 0; }
			.measurement-entry-dialog .modal-header { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, auto) minmax(0, 1fr); align-items: center; }
			.measurement-entry-dialog .modal-actions { justify-self: end; }
			.measurement-entry-dialog .modal-header .title-section .modal-title { max-width: 100%; }
			.measurement-entry-dialog .modal-title,
			.measurement-entry-size { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
			.measurement-entry-size { max-width: 52vw; font-size: 16px; }
			.measurement-reading-control { display: flex; align-items: center; gap: 2px; min-width: 0; }
			.measurement-reset { flex: none; padding: 2px; min-width: 24px; height: 32px; color: var(--text-muted); }
			.measurement-reset[hidden] { display: none; }
			.measurement-deviation { min-width: 0; line-height: 1.25; font-variant-numeric: tabular-nums; }
			.measurement-context { overflow-wrap: anywhere; }
			.measurement-entry-progress { position: sticky; top: -8px; z-index: 1; background: var(--fg-color); padding-block: 4px; }
			.measurement-metrics { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
			.measurement-metrics[hidden] { display: none; }
			.measurement-metric { padding: 4px 8px; border: 1px solid var(--border-color); border-radius: 8px; }
			.measurement-metric strong { display: block; font-size: 18px; font-variant-numeric: tabular-nums; }`;
		document.head.append(style);
	}

	function open_report(report, on_close) {
		ensure_entry_style();
		const dialog = new frappe.ui.Dialog({
			title: __("Garment Measurement"),
			fields: [],
		});
		let next_report;
		dialog.$wrapper.one("hidden.bs.modal", () => {
			dialog.$wrapper.remove();
			if (next_report) open_report(next_report, on_close);
			else on_close?.();
		});
		new MeasurementEntry(dialog, dialog.body, report, next => {
			next_report = next;
			dialog.hide();
		}).show();
	}

	class MeasurementEntry {
		constructor(dialog, root, report, on_continue) {
			this.dialog = dialog;
			this.root = root;
			this.report = report;
			this.on_continue = on_continue;
			this.dialog.$wrapper.addClass("measurement-entry-dialog");
			this.size_heading = text_element("strong", "", "measurement-entry-size");
			this.dialog.header.find(".modal-actions").before(this.size_heading);
			this.scroll_area = dialog.modal_body[0];
			this.progress = text_element("h5", "");
			this.progress_header = text_element("div", "", "measurement-entry-progress");
			this.metrics = text_element("div", "", "measurement-metrics");
			this.metrics.setAttribute("role", "status");
			this.defective_count = text_element("strong", "");
			this.defective_rate = text_element("strong", "");
			const count_metric = text_element("div", "", "measurement-metric");
			count_metric.append(text_element("small", __("Defective Samples")), this.defective_count);
			const rate_metric = text_element("div", "", "measurement-metric");
			rate_metric.append(text_element("small", __("Defect Rate")), this.defective_rate);
			this.metrics.append(count_metric, rate_metric);
			this.batch_progress = text_element("p", "", "small text-muted mb-1");
			this.progress_header.append(this.batch_progress, this.progress, this.metrics);
			this.readings = text_element("div", "", "measurement-reading-grid");
			this.draft_status = text_element("span", "", "text-muted");
			this.draft_status.setAttribute("role", "status");
			this.draft_retry = text_element("button", __("Retry"), "btn btn-link btn-xs");
			this.draft_retry.type = "button";
			this.draft_retry.hidden = true;
			this.draft_retry.addEventListener("click", () => this.flush_draft());
			this.draft_notice = text_element("div", "", "mb-2");
			this.draft_notice.hidden = true;
			this.draft_notice.append(this.draft_status, this.draft_retry);
			this.status = text_element("p", "", "text-muted mt-2 mb-0");
			this.status.setAttribute("role", "status");
			this.summary = text_element("p", "", "mt-2 mb-0");
			this.last_defects = text_element("p", "", "text-danger measurement-context mt-2 mb-0");
			this.last_defects.setAttribute("aria-live", "polite");
			this.context = text_element("p", "", "text-muted measurement-context");
			this.root.append(this.context,
				this.progress_header, this.draft_notice, this.readings, this.status, this.summary, this.last_defects);
		}

		show() {
			const viewport = window.visualViewport;
			const resize = () => {
				this.dialog.$wrapper[0].style.setProperty("--measurement-viewport", `${viewport?.height ?? window.innerHeight}px`);
				this.reveal_input(document.activeElement);
			};
			viewport?.addEventListener("resize", resize);
			const retry = () => this.flush_draft();
			window.addEventListener("online", retry);
			this.dialog.$wrapper.one("hidden.bs.modal", () => {
				viewport?.removeEventListener("resize", resize);
				window.removeEventListener("online", retry);
				clearTimeout(this.draft_timer);
			});
			this.dialog.$wrapper.one("shown.bs.modal", () => {
				resize();
				this.focus_next_action();
			});
			this.render();
			this.dialog.show();
		}

		render() {
			const {
				completed_samples, sample_count, submitted, defective_samples, major_defects,
				defect_rate, last_sample_defects, batch, size_sample_number, size_sample_count,
			} = this.report;
			const size = `${__("Size")} ${this.report.size_code}`;
			const key_only = this.report.second_sample_key_only ? " " + __("(Key Measurements)") : "";
			this.size_heading.textContent = size + key_only;
			this.size_heading.title = this.size_heading.textContent;
			this.context.textContent = [...new Set([this.report.style_no, this.report.production_order, this.report.unit])].join(" · ");
			this.batch_progress.hidden = !batch;
			this.batch_progress.textContent = batch
				? __("All sizes: {0} / {1} pieces saved · Size {2} of {3}", [batch.completed, batch.total, batch.position, batch.size_count])
				: "";
			this.metrics.hidden = !this.report.has_tolerance;
			this.defective_count.textContent = `${defective_samples} / ${completed_samples}`;
			this.defective_rate.textContent = defect_rate == null ? "—" : `${Number(defect_rate).toFixed(2)}%`;
			this.metrics.classList.toggle("text-danger", defective_samples > 0);
			this.summary.textContent = this.report.has_tolerance && completed_samples
				? __("Major Defects: {0}", [major_defects])
				: "";
			this.last_defects.textContent = last_sample_defects.length ? __(
				"Sample {0}: {1}",
				[completed_samples, last_sample_defects.map(defect => `${defect.point_name} ${this.defect_text(defect)}`).join(" · ")],
			) : "";
			this.readings.replaceChildren();
			this.status.textContent = "";
			clearTimeout(this.draft_timer);
			this.draft_request = null;
			this.draft_notice.hidden = true;
			this.draft_retry.hidden = true;
			this.inputs = [];
			this.reset_buttons = [];
			this.active_index = -1;
			this.progress.textContent = __("Saved {0} of {1} samples", [completed_samples, sample_count]);
			if (submitted) {
				this.status.textContent = batch && !batch.next_report
					? __("All-size measurement completed.")
					: __("Measurement report submitted.");
				if (batch?.next_report) {
					this.dialog.set_primary_action(__("Continue Size {0}", [batch.next_size]), async () => {
						const button = this.dialog.get_primary_btn();
						button.prop("disabled", true);
						try {
							const next = await measurement_call("resume_report", { name: batch.next_report });
							if (this.dialog.display) this.on_continue(next);
						} finally {
							button.prop("disabled", false);
						}
					});
					return;
				}
				this.dialog.set_primary_action(__("Open Report"), () => {
					this.dialog.hide();
					frappe.set_route("Form", "Garment Measurement Report", this.report.name);
				});
				return;
			}
			if (completed_samples === sample_count) {
				this.dialog.set_primary_action(__("Submit Report"), () => this.submit());
				return;
			}

			this.progress.textContent = __("Sample {0} of {1}", [size_sample_number, size_sample_count]);
			this.status.textContent = __("Saved {0} of {1} samples", [completed_samples, sample_count]);
			this.draft_values = this.report.points.map((_, index) => this.report.draft_values[index] ?? null);
			this.confirmed_values = [...this.draft_values];
			if (this.confirmed_values.some(value => value !== null)) {
				this.set_draft_status(__("Sample draft restored."));
			}
			this.inputs = this.report.points.map((point, index) => {
				const row = text_element("div", "", "measurement-reading-row");
				const details = document.createElement("span");
				details.append(
					text_element("strong", point.name),
					text_element("small", __("Standard {0} {1}", [this.format_measurement(point.target), this.report.unit]), "text-muted"),
				);
				if (point.tolerance) {
					details.append(text_element("small", __("Tolerance −{0} / +{1} {2}", [
						...point.tolerance.map(value => this.format_measurement(value)), this.report.unit,
					]), "text-muted"));
				}
				const notice = text_element("span", "", "measurement-deviation");
				const deviation = text_element("strong", "");
				const verdict = text_element("small", "");
				notice.append(deviation, verdict);
				notice.setAttribute("aria-live", "polite");
				const input = document.createElement("input");
				input.type = "text";
				input.inputMode = this.report.unit === "in" ? "text" : "decimal";
				input.setAttribute("aria-label", point.name);
				input.autocomplete = "off";
				input.className = "form-control";
				const restored = this.draft_values[index];
				if (restored !== null) input.value = this.format_measurement(restored);
				const reset = text_element("button", "", "btn btn-default measurement-reset");
				reset.type = "button";
				reset.hidden = true;
				reset.title = __("Clear {0}", [point.name]);
				reset.setAttribute("aria-label", reset.title);
				reset.innerHTML = frappe.utils.icon("refresh", "sm");
				reset.addEventListener("pointerdown", event => event.preventDefault());
				reset.addEventListener("click", () => {
					if (this.saving) return;
					input.value = "";
					input.dispatchEvent(new Event("input"));
					this.record_reading(index, input);
					input.focus();
				});
				this.reset_buttons.push(reset);
				input.addEventListener("focus", () => {
					this.active_index = index;
					this.refresh_reset();
					this.reveal_input(input);
				});
				input.addEventListener("blur", () => {
					const value = this.parse_measurement(input.value);
					if (this.report.unit === "in" && value !== null) input.value = this.format_measurement(value);
					this.record_reading(index, input);
				});
				const show_deviation = () => {
					const value = this.parse_measurement(input.value);
					const result = value === null ? null : this.check_tolerance(point, value);
					notice.classList.toggle("text-success", result?.status === "pass");
					notice.classList.toggle("text-danger", result?.status === "fail");
					deviation.textContent = result ? `${result.deviation} ${this.report.unit}` : "";
					verdict.textContent = result?.label ?? "";
				};
				show_deviation();
				input.addEventListener("input", () => {
					show_deviation();
					this.refresh_reset();
					clearTimeout(this.draft_timer);
					this.draft_timer = setTimeout(() => this.record_reading(index, input), 650);
				});
				input.addEventListener("keydown", event => {
					if (event.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
					const enter = event.key === "Enter";
					const forward_tab = event.key === "Tab" && this.parse_measurement(input.value) !== null;
					if (!enter && !forward_tab) return;
					event.preventDefault();
					event.stopPropagation();
					if (this.saving || event.repeat || !this.valid(input)) return;
					const next = this.inputs[index + 1];
					if (next) next.focus();
					else this.save();
				});
				const control = text_element("div", "", "measurement-reading-control");
				control.append(input, reset);
				row.append(details, control, notice);
				this.readings.append(row);
				return input;
			});
			this.dialog.set_primary_action(__("Save Sample"), () => this.save());
		}

		focus_next_action() {
			if (!this.dialog.display) return;
			const next = this.inputs.find(input => !input.value) ?? this.inputs[0] ?? this.dialog.get_primary_btn()[0];
			next?.focus();
		}

		set_draft_status(message, retry = false) {
			this.draft_status.textContent = message;
			this.draft_notice.hidden = false;
			this.draft_retry.hidden = !retry;
		}

		record_reading(index, input) {
			clearTimeout(this.draft_timer);
			if (this.saving) return;
			const value = this.parse_measurement(input.value);
			if (value === null && input.value.trim()) return;
			if (this.draft_values[index] === value) return;
			this.draft_values[index] = value;
			this.flush_draft();
		}

		draft_needs_save() {
			const changed = this.draft_values.filter((value, index) => value !== this.confirmed_values[index]);
			// Persist a reset of an already saved reading even before three more entries.
			return changed.length >= 3 || changed.includes(null);
		}

		async flush_draft() {
			if (this.saving || this.draft_pending || !this.inputs.length) return;
			if (!this.draft_request && !this.draft_needs_save()) return;
			this.draft_request ??= {
				name: this.report.name,
				sample_number: this.report.completed_samples + 1,
				revision: this.report.draft_revision,
				values: [...this.draft_values],
			};
			this.set_draft_status(__("Saving sample draft…"));
			const draft = this.draft_request;
			this.draft_pending = frappe.xcall("garment_measurement.api.save_sample_draft", draft, "POST", { silent: true });
			try {
				this.report.draft_revision = await this.draft_pending;
				this.confirmed_values = draft.values;
				this.draft_request = null;
				this.set_draft_status(__("Sample draft autosaved."));
			} catch {
				this.set_draft_status(__("Draft save could not be confirmed."), true);
				return;
			} finally {
				this.draft_pending = null;
			}
			this.flush_draft();
		}

		refresh_reset() {
			this.reset_buttons.forEach((button, index) => {
				button.hidden = index !== this.active_index - 1 || !this.inputs[index]?.value.trim();
			});
		}

		reveal_input(input) {
			if (!this.inputs.includes(input)) return;
			const area = this.scroll_area.getBoundingClientRect();
			const field = input.getBoundingClientRect();
			const viewport = window.visualViewport;
			const bottom = Math.min(area.bottom, viewport ? viewport.offsetTop + viewport.height : window.innerHeight);
			const top = Math.max(area.top, this.progress_header.getBoundingClientRect().bottom, viewport?.offsetTop ?? 0);
			if (field.bottom > bottom - 16) this.scroll_area.scrollTop += field.bottom - bottom + 16;
			else if (field.top < top + 8) this.scroll_area.scrollTop -= top + 8 - field.top;
		}

		format_measurement(value) {
			if (this.report.unit !== "in") return value;
			const number = Number(value);
			const ticks = Math.round(Math.abs(number) * 16);
			if (ticks / 16 !== Math.abs(number)) return value;
			const whole = Math.floor(ticks / 16);
			let numerator = ticks % 16;
			if (!numerator) return String(number);
			let denominator = 16;
			while (numerator % 2 === 0) {
				numerator /= 2;
				denominator /= 2;
			}
			return `${number < 0 ? "-" : ""}${whole ? whole + " " : ""}${numerator}/${denominator}`;
		}

		defect_text({ deviation, excess, unit }) {
			return __("Major defect: deviation {0} {1}, beyond tolerance {2} {1}", [
				deviation, unit, excess,
			]);
		}

		check_tolerance(point, value) {
			// Compare ten-thousandths to match the server's decimal comparisons at the tolerance limits.
			const difference = Math.round(value * 10000) - Math.round(point.target * 10000);
			const signed = amount => `${amount > 0 ? "+" : ""}${this.format_measurement(amount / 10000)}`;
			const deviation = signed(difference);
			if (!point.tolerance) return { deviation, label: __("No tolerance set") };
			const [minus, plus] = point.tolerance.map(limit => Math.round(limit * 10000));
			if (difference >= -minus && difference <= plus) {
				return { deviation, status: "pass", label: __("Within tolerance") };
			}
			const excess = difference < 0 ? difference + minus : difference - plus;
			return {
				deviation,
				status: "fail",
				label: __("Beyond tolerance {0}", [signed(excess)]),
			};
		}

		parse_measurement(raw) {
			const value = raw.trim();
			if (this.report.unit === "in") {
				const fraction = value.match(/^\+?(?:(\d+)\s+)?(\d+)\/(2|4|8|16)$/);
				if (fraction) {
					const [, whole = "0", numerator, denominator] = fraction;
					const total = Number(whole) + Number(numerator) / Number(denominator);
					return Number(numerator) < Number(denominator) && total < 1000000 ? total : null;
				}
			}
			if (!/^\+?(?:\d+(?:[.,]\d{0,4})?|[.,]\d{1,4})$/.test(value)) return null;
			const number = Number(value.replace(",", "."));
			return number < 1000000 ? number : null;
		}

		valid(input) {
			if (this.parse_measurement(input.value) !== null) return true;
			this.status.textContent = this.report.unit === "in"
				? __("Enter a decimal or an inch fraction such as 30 1/16.")
				: __("Enter a non-negative measurement with up to four decimal places.");
			input.focus();
			return false;
		}

		async save() {
			if (this.saving || !this.inputs.every(input => this.valid(input))) return;
			const values = this.inputs.map(input => this.parse_measurement(input.value));
			const button = this.dialog.get_primary_btn();
			this.saving = true;
			this.inputs.forEach(input => { input.readOnly = true; });
			button.prop("disabled", true);
			this.status.textContent = __("Saving sample…");
			let saved = false;
			try {
				await this.draft_pending?.catch(() => {});
				this.report = await measurement_call("save_sample", {
					name: this.report.name,
					sample_number: this.report.completed_samples + 1,
					draft_revision: this.report.draft_revision,
					values,
				});
				this.render();
				saved = true;
			} catch {
				this.status.textContent = __("Sample was not confirmed. Retry saving this sample.");
				this.inputs.forEach(input => { input.readOnly = false; });
				if (this.dialog.display) this.inputs.at(-1).focus();
			} finally {
				button.prop("disabled", false);
				this.saving = false;
				if (saved) this.focus_next_action();
			}
		}

		async submit() {
			const button = this.dialog.get_primary_btn();
			if (this.saving) return;
			this.saving = true;
			button.prop("disabled", true);
			try {
				this.report = await measurement_call("submit_report", { name: this.report.name });
				this.render();
			} finally {
				button.prop("disabled", false);
				this.saving = false;
				this.focus_next_action();
			}
		}
	}

	frappe.garment_measurement = { call: measurement_call, text_element, open_report };
})();
