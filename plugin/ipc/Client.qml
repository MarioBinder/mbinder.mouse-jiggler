pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io
import "../Safety.js" as Safety

Singleton {
    id: root
    property bool ready: false
    property var snapshot: ({})
    property var queue: []
    property var current: []
    property bool refreshPending: true
    property bool timedOut: false
    property string localError: ""
    property string lastAdopted: ""
    readonly property real minutes: ready ? snapshot.minutes : 1
    readonly property int size: ready ? snapshot.size : 200
    readonly property bool armed: ready && snapshot.armed === true
    readonly property bool moving: ready && snapshot.state === "moving"
    readonly property bool testing: ready && snapshot.state === "test"
    readonly property bool changing: queue.length > 0 || (current.length > 0 && current[0] !== "status")
    readonly property string state: ready ? snapshot.state : "loading"
    readonly property string message: localError || (ready ? snapshot.message : "")

    function refresh() {
        refreshPending = true
        schedule.restart()
    }

    function submit(args) {
        localError = ""
        queue = queue.concat([args])
        schedule.restart()
    }

    function start() { submit(["start"]) }
    function preview() { submit(["test"]) }
    function stop() {
        queue = []
        submit(["stop"])
    }

    function save(m, s) {
        if (!Safety.validSettings(m, s)) {
            localError = "settings"
            return false
        }
        if (m !== minutes || s !== size) submit(["configure", String(m), String(s)])
        return true
    }

    function adoptSettings(settings) {
        if (!settings || (settings.minutes === undefined && settings.size === undefined)) return
        var m = Number(settings.minutes === undefined ? 1 : settings.minutes)
        var s = Number(settings.size === undefined ? 200 : settings.size)
        var key = JSON.stringify([m, s])
        if (!Safety.validSettings(m, s) || key === lastAdopted) return
        lastAdopted = key
        save(m, s)
    }

    function runNext() {
        if (request.running || current.length) return
        if (queue.length) {
            current = queue[0]
            queue = queue.slice(1)
        } else if (refreshPending) {
            current = ["status"]
            refreshPending = false
        } else return
        timedOut = false
        request.command = ["omarchy-shell", "mbinder.mouse-jiggler"].concat(current)
        request.running = true
        watchdog.restart()
    }

    function completed(code, output) {
        watchdog.stop()
        var command = current[0]
        var ok = !timedOut && code === 0
        if (command === "status") {
            var data = null
            if (ok && output.length < 16384) {
                try { data = JSON.parse(output) } catch (_) {}
            }
            if (ok && Safety.validStatus(data)) {
                snapshot = data
                ready = true
                if (localError === "connection") localError = ""
            } else {
                ready = false
                localError = "connection"
            }
        } else {
            if (command === "configure") ok = ok && output.trim() === "true"
            if (!ok) {
                localError = command === "configure" ? "save" : "connection"
                // A failed save must never be followed by Start with stale settings.
                queue = queue.filter(function(args) { return args[0] === "stop" })
            }
            refreshPending = true
        }
        current = []
        schedule.restart()
    }

    Timer { id: schedule
        interval: 0
        onTriggered: root.runNext() }
    Timer {
        interval: root.armed || root.moving || root.testing ? 1000 : 3000
        running: true
        repeat: true
        onTriggered: root.refresh()
    }
    Timer { id: watchdog
        interval: 5000
        onTriggered: {
            root.timedOut = true
            request.signal(9)
        }
    }
    Process { id: request
        stdout: StdioCollector { id: response }
        onExited: function(code) { root.completed(code, String(response.text)) }
    }
    Component.onCompleted: refresh()
}
