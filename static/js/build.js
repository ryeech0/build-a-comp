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
const ARCH_BADGE = {
    "Anchor":        "bg-primary",
    "Smoke":         "bg-success",
    "Space Maker":   "bg-danger",
    "Second Entry":  "bg-warning text-dark",
    "Flash":         "bg-info",
    "Lurker":        "bg-secondary",
    "Recon":         "bg-light text-dark",
    "Op Crutch":     "bg-transparent border border-light text-light"
};

const $slots = $("#slots-container .slot-card");
const $palette = $("#agent-palette");
const comp = new Array(5).fill(null);

function displayName(slug) {
    return agentsDict[slug] ? agentsDict[slug].block_name : slug;
}

function agentModal() {
    return bootstrap.Modal.getOrCreateInstance("#agentModal");
}

function updateSlotUI() {
    $slots.each(function (i) {
        const agent = comp[i];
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

function firstEmptySlot() {
    return comp.indexOf(null);
}

function addAgent(agent) {
    if (!agent) return;
    if (comp.includes(agent)) {
        showToast(displayName(agent) + " is already in your comp.");
        return;
    }
    const idx = firstEmptySlot();
    if (idx === -1) {
        showToast("Comp is full (5 agents). Clear a slot first.");
        return;
    }
    comp[idx] = agent;
    updateSlotUI();
    renderSuggestions(currentSuggestions);
    agentModal().hide();
    socket.emit("build_agent_selected", agent);
}

function removeAgent(idx) {
    const agent = comp[idx];
    if (!agent) return;
    comp.splice(idx, 1); // remove and shift remaining agents left
    comp.push(null);     // keep comp at 5 slots
    updateSlotUI();
    clearCompStats();
    renderSuggestions(currentSuggestions);
    socket.emit("build_agent_removed", agent);
}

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
                addAgent(slug);
            });
        });
});

// --- Suggestion cards ---
const $suggestionGrid = $("#suggestion-grid");

// Default suggestions before any agent is picked: first 4 agents A-Z
const defaultSuggestions = {};
Object.keys(agentsDict)
    .sort(function (a, b) { return displayName(a).localeCompare(displayName(b)); })
    .slice(0, 4)
    .forEach(function (slug) { defaultSuggestions[slug] = agentsDict[slug]; });

let currentSuggestions = defaultSuggestions;

// Normalize a suggestion payload value into { block_name, class, archetype }.
// Accepts an archetype array (current server shape) or an object; falls back to agentsDict.
function resolveSuggestion(slug, data) {
    const base = agentsDict[slug] || {};
    if (Array.isArray(data)) {
        return { block_name: base.block_name || slug, class: base.class, archetype: data };
    }
    data = data || {};
    return {
        block_name: data.block_name || base.block_name || slug,
        class: data.class || base.class,
        archetype: data.archetype || base.archetype || []
    };
}

function buildSuggestionCard(slug, data) {
    const info = resolveSuggestion(slug, data);
    const meta = CLASS_META[info.class] || { border: "border-secondary" };

    const $col = $("<div>", { class: "col" });

    const $card = $("<button>", {
        type: "button",
        class: "suggestion-card btn btn-dark w-100 h-100 text-start border-2 " + meta.border + " rounded-3 px-3 py-2",
        "data-agent": slug,
        title: "Add " + info.block_name + " to composition"
    });

    const $row = $("<div>", { class: "row g-2 align-items-center flex-nowrap" });

    const $imgCol = $("<div>", { class: "col-3" });
    const $img = $("<img>", {
        class: "img-fluid object-fit-contain",
        src: "/static/icons/" + slug + "_icon.png",
        alt: info.block_name,
        draggable: false
    });

    const $body = $("<div>", { class: "col-9 d-flex flex-column gap-1 overflow-hidden" });
    const $name = $("<div>", {
        class: "text-white fw-bold text-truncate",
        text: info.block_name
    });
    const $badges = $("<div>", { class: "d-flex flex-wrap gap-1" });

    (info.archetype || []).forEach(function (arch) {
        $badges.append($("<span>", {
            class: "badge " + (ARCH_BADGE[arch] || "bg-secondary"),
            text: arch
        }));
    });

    $body.append($name, $badges);
    $imgCol.append($img);
    $row.append($imgCol, $body);
    $card.append($row);
    $col.append($card);

    $card.on("click", function () {
        addAgent(slug);
    });

    return $col;
}

// Render suggestions in server order, skipping unknown agents and agents already in the comp
function renderSuggestions(dict) {
    if (!$suggestionGrid.length) return;
    $suggestionGrid.empty();

    let rendered = 0;
    Object.keys(dict || {}).forEach(function (slug) {
        if (!agentsDict[slug] || comp.includes(slug)) return;
        $suggestionGrid.append(buildSuggestionCard(slug, dict[slug]));
        rendered++;
    });

    if (rendered === 0) {
        $suggestionGrid.append($("<div>", {
            class: "col-12 text-white-50 small",
            text: "No suggestions available."
        }));
    }
}

// --- Map selection dropdown ---
function selectedMap() {
    return String($("#buildMapMenu .dropdown-item.active").data("map")).toLowerCase();
}

$("#buildMapMenu .dropdown-item").on("click", function (e) {
    e.preventDefault();
    $("#buildMapMenu .dropdown-item").removeClass("active");
    $(this).addClass("active");
    $("#buildMapBtn").text($(this).data("map"));
    socket.emit("build_map_selected", selectedMap());
});

$("#clear-comp-btn").on("click", function () {
    comp.forEach(function (agent) {
        if (agent) socket.emit("build_agent_removed", agent);
    });
    comp.fill(null);
    updateSlotUI();
    clearCompStats();
    currentSuggestions = defaultSuggestions;
    renderSuggestions(currentSuggestions);
    showToast("Comp cleared.");
});

$slots.each(function (i) {
    const $slot = $(this);

    $slot.on("click", function (e) {
        if ($(e.target).closest(".slot-remove").length) return;
        if (comp[i]) {
            removeAgent(i);
        } else {
            agentModal().show();
        }
    });

    $slot.find(".slot-remove").on("click", function (e) {
        e.stopPropagation();
        removeAgent(i);
    });
});

function showToast(msg) {
    $(".toast-body").text(msg);
    const bsToast = new bootstrap.Toast("#toast", { delay: 2500 });
    bsToast.show();
}

// --- Socket events ---
socket.on("build_agents_suggestions_sent", function (data) {
    currentSuggestions = data || {};
    renderSuggestions(currentSuggestions);
});

// --- Composition stats ---
// Format a 0-1 fraction as a percentage string, or a placeholder if unavailable
function formatPercent(value) {
    const num = Number(value);
    if (value === null || value === undefined || !isFinite(num)) return "--%";
    return (num * 100).toFixed(1) + "%";
}

function renderCompStats(stats) {
    stats = stats || {};
    const classAnalysis = stats.class_analysis || {};
    const archetypeAnalysis = stats.archetype_analysis || {};

    $("#comp-winrate-value").text(formatPercent(stats.win_rate));
    $("#comp-pickrate-value").text(formatPercent(stats.pick_rate));
    $("#comp-class-coverage-value").text(formatPercent(classAnalysis.coverage));
    $("#comp-archetype-coverage-value").text(formatPercent(archetypeAnalysis.coverage));
}

function clearCompStats() {
    renderCompStats({});
}

socket.on("build_comp_stats_sent", function (data) {
    // Ignore late stats if the comp is no longer full
    if (firstEmptySlot() !== -1) {
        clearCompStats();
        return;
    }
    renderCompStats(data);
});

updateSlotUI();
socket.emit("build_map_selected", selectedMap());

