const agentsDict = window.agentsDict || {};
const CLASS_ORDER = ["duelist", "initiator", "controller", "sentinel"];
const CLASS_META = {
    duelist:    { label: "Duelist",    color: "text-danger" },
    initiator:  { label: "Initiator",  color: "text-warning" },
    controller: { label: "Controller", color: "text-success" },
    sentinel:   { label: "Sentinel",   color: "text-primary" }
};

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
            $slot.addClass("filled");
        } else {
            $empty.removeClass("d-none");
            $icon.addClass("d-none");
            $overlay.addClass("d-none");
            $remove.addClass("d-none");
            $slot.removeClass("filled");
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
        class: "class-header " + meta.color,
        text: meta.label
    }));

    Object.keys(agentsDict)
        .filter(function (slug) { return agentsDict[slug].class === cls; })
        .sort(function (a, b) { return displayName(a).localeCompare(displayName(b)); })
        .forEach(function (slug) {
            const blockName = displayName(slug);

            const $card = $("<div>", {
                class: "palette-card d-flex flex-column align-items-center gap-1 border border-white/20 bg-white/5 rounded-3 p-2 cursor-pointer",
                "data-agent": slug
            });

            const $img = $("<img>", {
                src: "/static/icons/" + slug + "_icon.png",
                alt: blockName,
                draggable: false
            });

            const $name = $("<div>", {
                class: "text-white fw-bold small text-center",
                text: blockName
            });

            $card.append($img, $name);
            $palette.append($card);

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

// --- Map filter dropdown label ---
$("#mapFilterMenu .dropdown-item").on("click", function (e) {
    e.preventDefault();
    $("#mapFilterMenu .dropdown-item").removeClass("active");
    $(this).addClass("active");
    $("#mapFilterBtn").text($(this).data("map"));
});

// --- Stats table sorting ---
let sortState = { key: null, dir: null };

window.applyStatsSort = function () {
    const key = sortState.key;
    const dir = sortState.dir;

    const $ths = $("#agent-stats-table th[data-sort]");
    $ths.removeClass("sort-asc sort-desc")
        .find(".sort-icon").attr("class", "bi bi-arrow-down-up sort-icon");

    if (!key) return;

    const $active = $ths.filter(`[data-sort="${key}"]`);
    $active.addClass(dir === "asc" ? "sort-asc" : "sort-desc")
        .find(".sort-icon").attr("class", dir === "asc" ? "bi bi-sort-up sort-icon" : "bi bi-sort-down sort-icon");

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
};

$("#agent-stats-table th[data-sort]").on("click", function () {
    const key = $(this).data("sort");
    if (sortState.key === key) {
        sortState.dir = sortState.dir === "asc" ? "desc" : "asc";
    } else {
        sortState.key = key;
        sortState.dir = "asc";
    }
    window.applyStatsSort();
});

function showToast(msg) {
    $(".toast-body").text(msg);
    const bsToast = new bootstrap.Toast("#toast", { delay: 2500 });
    bsToast.show();
}

updateSlotUI("a");
updateSlotUI("b");
