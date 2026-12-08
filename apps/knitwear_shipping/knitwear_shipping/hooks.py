app_name = "knitwear_shipping"
app_title = "Knitwear Shipping"
app_publisher = "Shipping App Maintainers"
app_description = "Shipping document and permit drafts"
app_email = ""
app_license = "MIT"

fixtures = [{
    "dt": "Role",
    "filters": [["name", "in", ["Shipping User", "Shipping Manager", "Export Warehouse", "Export Finance"]]],
}]

after_install = "knitwear_shipping.dispatch_setup.setup_dispatch"
after_migrate = "knitwear_shipping.dispatch_setup.setup_dispatch"

scheduler_events = {"cron": {"0 8 * * *": ["knitwear_shipping.dispatch_dashboard.send_freight_reminders"]}}

override_whitelisted_methods = {
    "shipping_permit_lines": "knitwear_shipping.permit_lines.shipping_permit_lines",
}
