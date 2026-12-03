const socket = io();

const agentsDict = window.agentsDict || {};
const CLASS_ORDER = ["duelist", "initiator", "controller", "sentinel"];
const CLASS_META = {
    duelist:    { label: "Duelist",    color: "text-danger",  border: "border-danger" },
    initiator:  { label: "Initiator",  color: "text-warning", border: "border-warning" },
    controller: { label: "Controller", color: "text-success", border: "border-success" },
    sentinel:   { label: "Sentinel",   color: "text-primary", border: "border-primary" }
};
const SLOT_EMPTY_CLASSES = "border-secondary bg-white bg-opacity-10";
const SLOT_FILLED_CLASSES = "border-danger bg-danger bg-opacity-25";
const SORT_ICON_BASE = "sort-icon ms-1 small";

const $palette = $("#agent-palette");
const teams = {
    a: { comp: new Array(5).fill(null), $slots: $("#team-a-slots").children() },
    b: { comp: new Array(5).fill(null), $slots: $("#team-b-slots").children() }
};
let modalTarget = { team: null, slot: null };

function displayName(slug) {
    return agentsDict[slug] ? agentsDict[slug].block_name : slug;
}

function agentModal() {
    return bootstrap.Modal.getOrCreateInstance("#agentModal");
}

function updateSlotUI(teamKey) {
    const team = teams[teamKey];
    team.$slots.each(function (i) {
        const agent = team.comp[i];
        const $slot = $(this);
        const $empty = $slot.find(".slot-empty");
        const $icon = $slot.find(".slot-icon");
        const $overlay = $slot.find(".slot-name-overlay");
        const $remove = $slot.find(".slot-remove");

        if (agent) {
            $empty.addClass("d-none");
            $icon.removeClass("d-none").attr("src", "/static/icons/" + agent + "_icon.png").attr("alt", displayName(agent));
            $overlay.removeClass("d-none").text(displayName(agent));
            $remove.removeClass("d-none");
            $slot.removeClass(SLOT_EMPTY_CLASSES).addClass(SLOT_FILLED_CLASSES);
            $slot.attr("data-agent", agent);
        } else {
            $empty.removeClass("d-none");
            $icon.addClass("d-none");
            $overlay.addClass("d-none");
            $remove.addClass("d-none");
            $slot.removeClass(SLOT_FILLED_CLASSES).addClass(SLOT_EMPTY_CLASSES);
            $slot.removeAttr("data-agent");
        }
    });
}

function addAgent(teamKey, slotIdx, agent) {
    if (!agent) return;
    const team = teams[teamKey];
    if (team.comp.includes(agent)) {
        showToast(displayName(agent) + " is already on Team " + teamKey.toUpperCase() + ".");
        return;
    }
    if (team.comp[slotIdx] !== null) {
        showToast("That slot is already filled.");
        return;
    }
    team.comp[slotIdx] = agent;
    updateSlotUI(teamKey);
    agentModal().hide();
}

function removeAgent(teamKey, slotIdx) {
    teams[teamKey].comp[slotIdx] = null;
    updateSlotUI(teamKey);
}

// --- Modal palette (sorted alphabetically within each class) ---
CLASS_ORDER.forEach(function (cls) {
    const meta = CLASS_META[cls];
    $palette.append($("<div>", {
        class: "col-12 fw-bold text-uppercase text-start pt-3 border-bottom border-2 " + meta.color + " " + meta.border,
        text: meta.label
    }));

    Object.keys(agentsDict)
        .filter(function (slug) { return agentsDict[slug].class === cls; })
        .sort(function (a, b) { return displayName(a).localeCompare(displayName(b)); })
        .forEach(function (slug) {
            const blockName = displayName(slug);

            const $col = $("<div>", { class: "col" });

            const $card = $("<div>", {
                class: "palette-card d-flex flex-column align-items-center gap-1 rounded-3 p-2",
                "data-agent": slug
            });

            const $iconBox = $("<div>", { class: "ratio ratio-1x1 w-75" });
            const $img = $("<img>", {
                class: "object-fit-contain",
                src: "/static/icons/" + slug + "_icon.png",
                alt: blockName,
                draggable: false
            });

            const $name = $("<div>", {
                class: "text-white fw-bold small text-center",
                text: blockName
            });

            $iconBox.append($img);
            $card.append($iconBox, $name);
            $col.append($card);
            $palette.append($col);

            $card.on("click", function () {
                if (modalTarget.team !== null && modalTarget.slot !== null) {
                    addAgent(modalTarget.team, modalTarget.slot, slug);
                }
            });
        });
});

// --- Slot interactions per team ---
Object.keys(teams).forEach(function (teamKey) {
    teams[teamKey].$slots.each(function (i) {
        const $slot = $(this);

        $slot.on("click", function (e) {
            if ($(e.target).closest(".slot-remove").length) return;
            if (teams[teamKey].comp[i]) {
                removeAgent(teamKey, i);
            } else {
                modalTarget = { team: teamKey, slot: i };
                agentModal().show();
            }
        });

        $slot.find(".slot-remove").on("click", function (e) {
            e.stopPropagation();
            removeAgent(teamKey, i);
        });
    });
});

$("#clear-team-a-btn").on("click", function () {
    teams.a.comp.fill(null);
    updateSlotUI("a");
    showToast("Team A cleared.");
});

$("#clear-team-b-btn").on("click", function () {
    teams.b.comp.fill(null);
    updateSlotUI("b");
    showToast("Team B cleared.");
});

// --- Map filter dropdown (label + request data) ---
function selectedMap() {
    return String($("#mapFilterMenu .dropdown-item.active").data("map")).toLowerCase();
}

$("#mapFilterMenu .dropdown-item").on("click", function (e) {
    e.preventDefault();
    $("#mapFilterMenu .dropdown-item").removeClass("active");
    $(this).addClass("active");
    $("#mapFilterBtn").text($(this).data("map"));
    socket.emit("compare_map_selected", String($(this).data("map")).toLowerCase());
});

// --- Stats table sorting ---
let sortState = { key: null, dir: null };

function applyStatsSort() {
    const key = sortState.key;
    const dir = sortState.dir;

    const $ths = $("#agent-stats-table th[data-sort]");
    $ths.removeClass("sort-asc sort-desc")
        .find(".sort-icon").attr("class", "bi bi-arrow-down-up " + SORT_ICON_BASE + " opacity-50");

    if (!key) return;

    const $active = $ths.filter(`[data-sort="${key}"]`);
    $active.addClass(dir === "asc" ? "sort-asc" : "sort-desc")
        .find(".sort-icon").attr("class", (dir === "asc" ? "bi bi-sort-up " : "bi bi-sort-down ") + SORT_ICON_BASE);

    const rows = $("#agent-stats-table tbody tr").get();
    rows.sort(function (a, b) {
        let cmp = 0;
        if (key === "name") {
            cmp = $(a).find(".stats-agent-name").text()
                .localeCompare($(b).find(".stats-agent-name").text(), undefined, { sensitivity: "base" });
        } else {
            const va = parseFloat($(a).find(`td[data-stat='${key}']`).text());
            const vb = parseFloat($(b).find(`td[data-stat='${key}']`).text());
            const na = isNaN(va) ? -Infinity : va;
            const nb = isNaN(vb) ? -Infinity : vb;
            cmp = na - nb;
            if (cmp === 0) {
                cmp = $(a).find(".stats-agent-name").text()
                    .localeCompare($(b).find(".stats-agent-name").text(), undefined, { sensitivity: "base" });
            }
        }
        return dir === "desc" ? -cmp : cmp;
    });
    $.each(rows, function (_, row) {
        $("#agent-stats-table tbody").append(row);
    });
}

$("#agent-stats-table th[data-sort]").on("click", function () {
    const key = $(this).data("sort");
    if (sortState.key === key) {
        sortState.dir = sortState.dir === "asc" ? "desc" : "asc";
    } else {
        sortState.key = key;
        sortState.dir = "asc";
    }
    applyStatsSort();
});

function formatPct(value) {
    return typeof value === "number" ? (value * 100).toFixed(2) + "%" : "--%";
}

// --- Socket events: receive map data and fill the stats table ---
socket.on("map_data_sent", function (data) {
    $("#agent-stats-table tbody tr").each(function () {
        const stats = data[$(this).attr("data-agent")] || {};
        $(this).find("td[data-stat='pickrate']").text(formatPct(stats.pickrate));
        $(this).find("td[data-stat='winrate']").text(formatPct(stats.winrate));
        $(this).find("td[data-stat='nmwr']").text(formatPct(stats.nmwr));
    });
    applyStatsSort();
});

function showToast(msg) {
    $(".toast-body").text(msg);
    const bsToast = new bootstrap.Toast("#toast", { delay: 2500 });
    bsToast.show();
}

updateSlotUI("a");
updateSlotUI("b");
socket.emit("compare_map_selected", selectedMap());
