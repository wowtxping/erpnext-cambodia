# Accessories Management

Brand-free Frappe v16 Custom App for garment factory accessories warehouse management:

- **Receiving (`Accessory Receipt`)**: Select Production Order, tick required accessory types, enter document qty & actual received qty (supports `0` for unarrived trims), auto-compute variance, and generate `Accessory Record` entries filterable by style, customer, date, and accessory type.
- **QC Inspection (`Accessory Quality Inspection`)**: ISO 2859-1 AQL 2.5 automatic sample calculation, Critical/Major/Minor defect logging with piece/point tallies, photo attachment, QC signature, and QA review signature.
- **Trim Card (`Accessory Trim Card`)**: Photo capture per accessory with auto-displayed actual received qty, supervisor & QA dual signatures, and single-page A4 Base64 PDF export.
- **Put-away & 2D Warehouse Map**: Gate put-away until QC passed & Trim Card confirmed; interactive 2D shelf bin selector (`Accessory Shelf Location`).
- **Issuing (`Accessory Issue`) & Returning (`Accessory Return`)**: 20-cell work group selector, warehouse + receiver dual signatures, real-time stock updates, zero-remnant return with brand-protection notes, and full lifecycle closure.
- **Dashboard (`accessories-dashboard`)**: 5 real-time KPIs (including active Production Orders whose label-sewing stage `车唛` is not yet completed), filters, 2D shelf map, and inventory list.
