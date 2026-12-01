function sharedText(value) {
    return String(value || "").slice(0, 400).replace(/</g, "\uFF1C").replace(/>/g, "\uFF1E").replace(/&/g, "\uFF06")
}

function validSettings(minutes, size) {
    return Number.isFinite(minutes) && minutes >= 0.1 && minutes <= 240
        && Number.isInteger(size) && size >= 10 && size <= 2000
}

function validPosition(point) {
    return Array.isArray(point) && point.length === 2
        && point.every(function(value) { return Number.isFinite(value) && value >= 0 && value <= 100000 })
}

function validStatus(data) {
    return data !== null && typeof data === "object"
        && validSettings(data.minutes, data.size)
        && typeof data.armed === "boolean"
        && ["off", "waiting", "moving", "locked", "test"].indexOf(data.state) >= 0
        && ["", "complete", "input", "pointer", "keyboard", "stopped", "locked", "lock", "busy",
            "space", "size", "monitor", "reset", "blocked", "backend", "settings", "save"].indexOf(data.message) >= 0
}
