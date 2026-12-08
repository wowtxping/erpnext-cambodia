"use strict";
frappe.pages["shipping-permits"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({ parent: wrapper, title: "许可证与额度", single_column: true });
    const main = page.main[0];
    main.replaceChildren();
    const el = (tag, text, parent) => {
        const node = document.createElement(tag);
        if (text) node.textContent = text;
        if (parent) parent.appendChild(node);
        return node;
    };
    const root = el("div", "", main);
    root.setAttribute("class", "container-fluid py-4 ship-quota");
    const style = document.createElement("style");
    style.textContent = ".ship-quota table { table-layout: fixed; width: 100%; } .ship-quota th.idx, .ship-quota td.idx { width: 2.5%; max-width: 2.8rem; padding-left: 0.15rem; padding-right: 0.15rem; white-space: nowrap; } .ship-quota th.item, .ship-quota td.item { width: 24%; white-space: normal; word-break: break-word; }";
    root.appendChild(style);
    const nav = el("nav", "", root);
    nav.setAttribute("aria-label", "页面导航");
    [["船务总览", "shipping-overview"], ["进出口单据", "shipping-documents"], ["许可证与额度", "shipping-permits"], ["出货派车", "export-dispatch"]].forEach(([label, route]) => {
        const button = el("button", label, nav);
        button.setAttribute("type", "button");
        button.setAttribute("class", "btn btn-default btn-sm mr-2 mb-3");
        button.addEventListener("click", () => frappe.set_route(route));
    });

    const daysUntil = (iso) => {
        const parts = String(iso).split("-").map(Number);
        const end = Date.UTC(parts[0], parts[1] - 1, parts[2]);
        const now = new Date();
        const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
        return Math.round((end - today) / 86400000);
    };
    const validityLine = (label, start, end) => {
        const days = daysUntil(end);
        const line = el("p", "", root);
        line.setAttribute("class", "mb-1");
        el("span", label + "：" + start + " 至 " + end + "，剩余 ", line);
        const daysNode = el("span", days + " 天", line);
        daysNode.style.fontWeight = "600";
        if (days <= 45) daysNode.style.color = "#c0392b";
    };
    validityLine("CDC-MASTER-LIST-2026", "2026-04-08", "2027-04-08");
    validityLine("OPA 031/26 JCTI", "2026-07-27", "2027-01-27");

    const host = el("div", "", root);
    const zh = {
        "ADHESIVE TAPE": "胶带",
        "AIR COMPRESSOR (5HP)": "空气压缩机（5匹）",
        "AIR CONDITIONER (1.5HP)": "空调（1.5匹）",
        "AIR CONDITIONER (2HP)": "空调（2匹）",
        "AIR CONDITIONER (3HP)": "空调（3匹）",
        "AIR CONDITIONER (5HP)": "空调（5匹）",
        "AUTO KNITTING MACHINE": "自动针织机",
        "AUTOMATIC WATER SOFTENER": "自动软水器",
        "BALL VALVE": "球阀",
        "BARCODE STICKER": "条码贴纸",
        "BELT WITH BUCKLE": "带扣腰带",
        "BRUSHING MACHINE": "刷毛机",
        "BUNDLE TICKET": "捆包票",
        "BUTTON SEWING MACHINE": "钉扣机",
        "CARBON PAPER": "复写纸",
        "CARDBOARD PAPER": "纸板",
        "CARE LABEL": "洗水唛",
        "CARTON BOX": "纸箱",
        "CASHMERE YARN": "羊绒纱",
        "CEILING FAN": "吊扇",
        "CELLOPHANE TAPE": "透明胶带",
        "CHECKING LAMP": "检验灯",
        "CHECKING TABLE": "检验台",
        "CHILLED WATER CIRCULATING FLANGE": "冷冻水循环法兰",
        "CHILLED WATER CIRCULATING PUMP(10HP)": "冷冻水循环泵（10匹）",
        "COMPUTERIZED NEEDLE": "电脑机针",
        "COOLING PAD": "湿帘",
        "COOLING PUMP (5HP)": "冷却泵（5匹）",
        "COOLING TOWER": "冷却塔",
        "COOLING WATER CIRCULATING FLANGE": "冷却水循环法兰",
        "COOLING WATER CIRCULATING PUMP (15HP)": "冷却水循环泵（15匹）",
        "CRAFT PAPER": "牛皮纸",
        "DEHYDRATIING MACHINE": "脱水机",
        "DEMOLISHING MACHINE": "拆除机",
        "DIESEL GENERATOR (500KVA)": "柴油发电机（500千伏安）",
        "DISINFECTION CABINET": "消毒柜",
        "DISTRIBUTION BOX": "配电箱",
        "DOUBLE SIDE TAPE": "双面胶",
        "DRAIN SOCKET (FOR COOLING PAD)": "排水接头（湿帘用）",
        "DRYING MACHINE": "烘干机",
        "DYEING MACHINE": "染色机",
        "ELASTIC BAND": "松紧带",
        "ELASTIC STRING": "松紧绳",
        "ELECTRIC POWER PANEL": "配电盘",
        "ELECTRIC WIRE( Dia: 10MM2)": "电线（10平方毫米）",
        "ELECTRIC WIRE( Dia: 240MM2)": "电线（240平方毫米）",
        "ELECTRIC WIRE( Dia: 25MM2)": "电线（25平方毫米）",
        "ELECTRIC WIRE( Dia: 35MM2)": "电线（35平方毫米）",
        "ELECTRIC WIRE( Dia: 50MM2)": "电线（50平方毫米）",
        "ELECTRONIC DISPLAY PANEL": "电子显示屏",
        "ELECTRONIC WEIGHING SCALE (10KG)": "电子秤（10公斤）",
        "EXHAUST FAN": "排风扇",
        "EYE LET": "鸡眼",
        "FABRIC BELT": "布带",
        "FAN-COIL UNIT": "风机盘管",
        "FIRST AID BOX": "急救箱",
        "FOAM": "泡棉",
        "FORKLIFT (3TON)": "叉车（3吨）",
        "GARMENT ADORNMENT": "成衣装饰件",
        "HAND DETACHER": "取钉器",
        "HAND PALLET TRUCK": "手动液压车",
        "HANG TAG": "吊牌",
        "HANGER SIZER": "衣架尺码夹",
        "HEAT TRANSFERRING MACHINE": "热转印机",
        "INTERLINING": "衬布",
        "IRONING BOARD": "烫台",
        "JET CUTTING MACHINE": "喷射裁剪机",
        "KNITTED FABRIC": "针织布",
        "KNITTING GAUGE": "针织针距规",
        "KNITTING MACHINE STAND": "针织机架",
        "LABEL BANDING MACHINE": "标签捆扎机",
        "LACE (1x3M)": "花边（1×3米）",
        "LAMP FRAME": "灯架",
        "LEATHER BELT WITH BUNKLE": "皮带（带扣）",
        "LEATHER PATCH": "皮牌",
        "LIGHT BOX": "灯箱",
        "LIGHTING TUBE": "灯管",
        "LINKING GAUGE": "套口针距规",
        "LINKING MACHINE": "套口机",
        "LINKING MACHINE STAND": "套口机架",
        "LOW-VOLTAGE SWITCHGEAR": "低压开关柜",
        "MAIN LABEL": "主唛",
        "MANNEQUIN": "人台",
        "MARKER PAPER": "唛架纸",
        "MATERIAL SHELF": "物料架",
        "MEASURING TAPE": "卷尺",
        "METAL BEAD": "金属珠",
        "METAL BUTTON": "金属扣",
        "METAL ZIPPER": "金属拉链",
        "NEEDLE DETECTING MACHINE": "验针机",
        "NYLON THREAD": "尼龙线",
        "NYLON ZIPPER": "尼龙拉链",
        "ONE NEEDLE SEWING MACHINE": "单针平车",
        "ORIENTED POLYPROPYLENE TAPE": "OPP胶带",
        "OVERLOCKING MACHINE": "包缝机",
        "PACKING MACHINE": "包装机",
        "PAPER STICKER": "纸质贴纸",
        "PLASTIC BASKET": "塑料筐",
        "PLASTIC BEAD": "塑料珠",
        "PLASTIC BUTTON": "塑料扣",
        "PLASTIC CONTAINER": "塑料箱",
        "PLASTIC HANGER": "塑料衣架",
        "PLASTIC PALLET": "塑料托盘",
        "PLASTIC PIN": "塑料针",
        "PLASTIC SHEET": "塑料片",
        "PLASTIC TAG PIN": "塑料吊牌枪针",
        "PLASTIC ZIPPER": "塑料拉链",
        "POLY BAG": "胶袋",
        "POLY SACK": "聚丙烯袋",
        "POLY VINYL CHLORIDE RULER": "PVC尺",
        "POLYESTER THREAD": "涤纶线",
        "POWER DISTRIBUTION CABINET": "配电柜",
        "POWER VOLTAGE REGULATOR": "稳压器",
        "PRESS MACHINE": "压烫机",
        "PRESSING BOARD": "烫板",
        "PRICE STICKER": "价格贴纸",
        "PRICE TICKET": "价格牌",
        "RETURN AIR FILTER SCREEN": "回风滤网",
        "REWINDING MACHINE": "复卷机",
        "RHINESTONE": "水钻",
        "RIBBON": "织带",
        "SECURITY TAG": "防盗扣",
        "SEWING NEEDLE": "缝针",
        "SHELL BUTTON": "贝壳扣",
        "SHOULDER TAPE": "肩带",
        "SIZE LABEL": "尺码唛",
        "SIZE MARK": "尺码标",
        "SOLID WAX": "固体蜡",
        "SPARE PART FOR KNITTING MACHINE": "针织机备件",
        "SPARE PART FOR LINKING MACHINE": "套口机备件",
        "SPARE PART FOR SEWING MACHINE": "缝纫机备件",
        "STEAM BOILER (3TON)": "蒸汽锅炉（3吨）",
        "STEAM BOILER (6TON)": "蒸汽锅炉（6吨）",
        "STEAM IRON": "蒸汽熨斗",
        "STEAM IRON PIPE (4M)": "蒸汽熨斗管（4米）",
        "STEAM VALVE": "蒸汽阀",
        "STITCH KNIFE": "拆线刀",
        "STOP VALVE": "截止阀",
        "STRAPPING TAPE": "打包带",
        "SUBLIMATION SHEET": "热升华转印纸",
        "SUPER TACK": "强力钉",
        "SUPER TAG VST, ILI": "防盗标（VST、ILI）",
        "SWITCH": "开关",
        "SWITCH BOX": "开关盒",
        "SYNTHETIC GLASS (1.8*0.8M)": "有机玻璃（1.8×0.8米）",
        "TABLE FOR PRODUCTION LINE": "产线工作台",
        "TAG GUN": "吊牌枪",
        "TAG PIN": "吊牌枪针",
        "TAILOR SCISSORS": "裁缝剪",
        "TAPE CUTTER": "胶带切割器",
        "TAPE PUNCH MACHINE": "打孔机",
        "TENSION SPRING": "拉力弹簧",
        "TEST PAPPER": "试纸",
        "THERMAL TRANSFER RIBBON": "热转印色带",
        "TISSUE PAPER": "薄页纸",
        "TWISTING MACHINE": "捻线机",
        "VACUUM CLEANER": "吸尘器",
        "VACUUM IRONING TABLE": "抽湿烫台",
        "WASHING MACHINE (100KG)": "洗衣机（100公斤）",
        "WASTE WATER TREATMENT PLANT": "污水处理设备",
        "WATER DISPENSER": "饮水机",
        "WATER SOFTENER TANK (5M3)": "软水罐（5立方米）",
        "WATER SOFTENNING SYSTEM": "软水系统",
        "WATER VENTILATION COOLING SYSTEM": "水帘降温系统",
        "WEIGHTING SCALE (1KG)": "秤（1公斤）",
        "WOODEN HANGER": "木衣架",
        "WOVEN BAG": "编织袋",
        "WOVEN FABRIC": "梭织布",
        "YARN": "纱线",
        "ZIPPER PULLER": "拉链头",
        "pullover / Collars": "套头衫 / 领片",
        "pullover / Front Panels": "套头衫 / 前片",
        "pullover / Back Panels": "套头衫 / 后片",
        "pullover / Right sleeves": "套头衫 / 右袖",
        "pullover / Left sleeves": "套头衫 / 左袖",
        "cardigan / Front Right Panels": "开衫 / 右前片",
        "cardigan / Front Left Panels": "开衫 / 左前片",
        "cardigan / Back Panels": "开衫 / 后片",
        "cardigan / Right Sleeves": "开衫 / 右袖",
        "cardigan / Left Sleeves": "开衫 / 左袖",
        "cardigan / collars": "开衫 / 领片",
        "KNITTED PULLOVER": "针织套头衫",
        "KNITTED CARDIGAN": "针织开衫"
    };
    const chinese = (text) => zh[text] || zh[String(text || "").toUpperCase()] || "";
    const asNumber = (value) => {
        const number = Number(value);
        return Number.isFinite(number) ? number : null;
    };
    const fmt = (number) => {
        if (number === null) return "—";
        if (Math.abs(number - Math.round(number)) < 1e-6) return String(Math.round(number));
        return String(number);
    };
    const quantityText = (qty, uom) => {
        const number = asNumber(qty);
        if (number === null) return "—";
        return uom ? fmt(number) + " " + uom : fmt(number);
    };
    const moneyText = (amount, currency) => {
        const number = asNumber(amount);
        if (number === null) return "—";
        const text = number.toLocaleString("en-US", { maximumFractionDigits: 2 });
        return currency ? text + " " + currency : text;
    };
    const unitPrice = (amount, qty, currency) => {
        const priceAmount = asNumber(amount);
        const priceQty = asNumber(qty);
        if (priceAmount === null || priceQty === null || priceQty === 0) return "—";
        return moneyText(priceAmount / priceQty, currency);
    };
    const table = (title, columns, rows, itemIndex) => {
        const area = el("section", "", host);
        area.setAttribute("class", "card p-3 my-3");
        el("h2", title, area);
        const wrap = el("div", "", area);
        wrap.setAttribute("class", "table-responsive");
        const grid = el("table", "", wrap);
        grid.setAttribute("class", "table table-bordered table-sm");
        const header = el("tr", "", el("thead", "", grid));
        columns.forEach((column, index) => {
            const th = el("th", column, header);
            th.setAttribute("scope", "col");
            if (index === 0) th.className = "idx";
            if (index === itemIndex) th.className = "item";
        });
        const body = el("tbody", "", grid);
        rows.forEach((cells) => {
            const tr = el("tr", "", body);
            cells.forEach((cell, index) => {
                const td = el("td", cell == null ? "" : String(cell), tr);
                if (index === 0) td.className = "idx";
                if (index === itemIndex) td.className = "item";
            });
        });
    };
    const used = 0;
    const remainingText = (qty, uom) => {
        const number = asNumber(qty);
        if (number === null) return "—";
        return quantityText(number - used, uom);
    };

    frappe.call({
        method: "shipping_permit_lines",
        callback: (r) => {
            const data = (r && r.message) || {};
            const cdc = data.cdc || [];
            const opaImport = data.opa_import || [];
            const opaExport = data.opa_export || [];
            table("CDC-MASTER-LIST-2026", ["行", "分类", "条目", "中文", "数量", "单价", "金额", "累计使用", "剩余"], cdc.map((row) => [
                row.idx,
                row.category,
                row.description,
                chinese(row.description),
                quantityText(row.quantity, row.uom),
                unitPrice(row.amount, row.quantity, row.currency),
                moneyText(row.amount, row.currency),
                quantityText(used, row.uom),
                remainingText(row.quantity, row.uom)
            ]), 2);
            table("OPA进片许可031/26 JCTI", ["行", "条目", "中文", "数量", "单价", "金额", "累计使用", "剩余"], opaImport.map((row) => {
                const name = row.description || row.panel_type;
                return [
                    row.idx,
                    name,
                    chinese(name),
                    quantityText(row.quantity, row.uom),
                    "—",
                    "—",
                    quantityText(used, row.uom),
                    remainingText(row.quantity, row.uom)
                ];
            }), 1);
            table("OPA出口许可031/26 JCTI", ["行", "条目", "中文", "数量", "单价", "金额", "累计使用", "剩余"], opaExport.map((row) => [
                row.idx,
                row.description,
                chinese(row.description),
                quantityText(row.quantity, row.uom),
                unitPrice(row.fob_amount, row.quantity, "USD"),
                moneyText(row.fob_amount, "USD"),
                quantityText(used, row.uom),
                remainingText(row.quantity, row.uom)
            ]), 1);
        },
        error: () => {
            el("p", "读取失败。请刷新后再试。", host);
        }
    });
};
