# Yarn Management

Brand-free Frappe v16 Custom App for garment factory yarn warehouse management:

- **Yarn Receiving (`Yarn Receipt`)**: Select Production Order, build single or blended yarn compositions (`Yarn Fiber Standard` with automatic GB/T 9994 moisture regain calculation and editable standard modal), record per-dye-lot document vs actual bags & weight (kg), and generate `Yarn Record` entries filterable by style, customer, date, composition, dye lot, and yarn count.
- **Yarn QC (`Yarn Quality Inspection`)**: ISO 2859-1 AQL 2.5 automatic bag & weight sampling, Critical/Major/Minor defect logging, yarn count deviation, gray-scale color grading under lightbox, wash shrinkage (before/after), and auto-computed blended moisture regain / moisture content check, with QC + QA dual signatures.
- **Dye-Lot Shade Card (`Yarn Shade Lot Card`)**: Auto-flagged when a Production Order has multiple dye lots for the same color; requires knitting swatch samples together, photographing under lightbox, recording gray-scale grade & swatch retention archive, QC + QA signatures, and single-page A4 Base64 PDF export.
- **Put-Away, Issue (`Yarn Issue`) & Return (`Yarn Return`)**: Gate put-away until QC passed; interactive 2D shelf picker; 20-cell work group selector (supporting in-house workshop or external mill); dual signatures; zero-remnant return (`0` kg allowed) with full lifecycle closure.
- **2D Yarn Dashboard (`yarn-dashboard`) & 2-Column Trilingual Home**: 5 real-time KPIs (including active styles' in-stock yarn weights & shelf locations), filters, 2D shelf grid (customer, receipt date, composition, bags & weight), and 9-card trilingual (ZH/EN/KM) mobile home.
