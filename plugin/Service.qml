import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import "Safety.js" as Safety

Item {
    id: root
    property var shell: null
    property var manifest: null
    readonly property bool ready: true
    readonly property bool changing: false
    property real minutes: 1
    property int size: 200
    property bool armed: false
    property bool locked: true
    property bool lockKnown: false
    property bool pendingRound: false
    property bool pendingAutomatic: false
    property real lastActivity: Date.now()
    property real now: Date.now()
    property string message: ""
    property var lastRun: ({})
    property bool gotResult: false
    property string requestedStopReason: ""
    property bool markerVisible: false
    property string markerScreen: ""
    property real markerX: 0
    property real markerY: 0
    readonly property bool moving: worker.running
    readonly property bool testing: previewTimer.running || pendingRound
    readonly property real waitSeconds: minutes * 60
    readonly property int remaining: Math.max(0, Math.min(Math.ceil(waitSeconds), Math.ceil(waitSeconds - (now - lastActivity) / 1000)))
    readonly property string state: moving ? "moving" : testing ? "test" : !armed ? "off" : locked ? "locked" : "waiting"
    readonly property string backend: decodeURIComponent(String(Qt.resolvedUrl("bin/jiggle.py")).replace(/^file:\/\//, ""))

    function adoptSettings(settings) {
        if (!settings) return
        var m = Number(settings.minutes === undefined ? 1 : settings.minutes)
        var s = Number(settings.size === undefined ? 200 : settings.size)
        if (Safety.validSettings(m, s) && (m !== minutes || s !== size)) {
            stop()
            minutes = m
            size = s
        }
    }

    function save(m, s) {
        if (!Safety.validSettings(m, s)) {
            message = "settings"
            return false
        }
        if (m === minutes && s === size) {
            message = ""
            return true
        }
        if (!shell || !shell.updateEntryInline("mbinder.mouse-jiggler", {minutes: m, size: s})) {
            message = "save"
            return false
        }
        minutes = m
        size = s
        lastActivity = Date.now()
        message = ""
        return true
    }

    function start() {
        if (moving) return
        message = ""
        armed = true
        lastActivity = Date.now()
        probeLock()
    }

    function stop() {
        markerVisible = false
        armed = false
        pendingRound = false
        previewTimer.stop()
        if (worker.running) {
            requestedStopReason = "stopped"
            worker.signal(15)
        }
        message = ""
    }

    function preview() {
        if (moving || testing) return
        message = ""
        previewTimer.start()
        probeLock()
    }

    function probeLock() {
        if (!lockProbe.running) lockProbe.running = true
    }

    function requestRound(automatic) {
        if (moving || pendingRound) return
        pendingAutomatic = automatic === true
        pendingRound = true
        probeLock()
    }

    function launchRound() {
        pendingRound = false
        if (pendingAutomatic && (!armed || !inputMonitor.isIdle || Date.now() - lastActivity < waitSeconds * 1000)) return
        if (!lockKnown || locked) {
            message = "locked"
            lastActivity = Date.now()
            return
        }
        gotResult = false
        requestedStopReason = ""
        markerVisible = false
        lastRun = ({})
        worker.command = ["python3", root.backend, "--size", String(size)]
        worker.running = true
    }

    function result(line) {
        if (line.length > 4096) return
        var data
        try { data = JSON.parse(line) } catch (_) { return }
        if (!data || typeof data !== "object") return
        if (data.event === "started") {
            markerScreen = typeof data.screen === "string" ? data.screen.slice(0, 128) : ""
            markerVisible = data.hidden === true && Safety.validPosition(data.position)
        }
        if ((data.event === "started" || data.event === "position") && Safety.validPosition(data.position)) {
            markerX = data.position[0]
            markerY = data.position[1]
        }
        if (data.event === "done" || data.event === "error") {
            if (data.reason === "stopped" && requestedStopReason) data.reason = requestedStopReason
            markerVisible = false
            gotResult = true
            lastRun = data
            var reasons = ["complete", "input", "pointer", "keyboard", "stopped", "locked", "busy", "space", "size", "monitor", "reset", "blocked", "backend"]
            message = reasons.indexOf(data.reason) >= 0 ? data.reason : "backend"
            if (data.event === "error" || ["busy", "blocked", "reset"].indexOf(message) >= 0) armed = false
        }
    }

    Variants {
        model: Quickshell.screens
        CursorMarker { service: root }
    }

    IdleMonitor {
        id: inputMonitor
        enabled: root.armed || root.moving || root.testing
        timeout: 0.1
        respectInhibitors: false
        onIsIdleChanged: {
            if (!isIdle && !root.moving) {
                root.lastActivity = Date.now()
                if (root.pendingAutomatic) root.pendingRound = false
            }
        }
    }

    Timer {
        interval: 250
        running: root.armed || root.moving || root.testing
        repeat: true
        onTriggered: {
            root.now = Date.now()
            if (root.armed && !root.moving && !root.testing && root.lockKnown && !root.locked
                    && inputMonitor.isIdle && root.now - root.lastActivity >= root.waitSeconds * 1000) root.requestRound(true)
        }
    }

    Timer {
        interval: 1000
        running: root.armed || root.moving || root.testing
        repeat: true
        onTriggered: root.probeLock()
    }

    Timer {
        id: previewTimer
        interval: 3000
        onTriggered: root.requestRound(false)
    }

    Process {
        id: lockProbe
        command: ["omarchy-shell", "lock", "isLocked"]
        stdout: StdioCollector { id: lockOutput }
        onExited: function(code) {
            var answer = String(lockOutput.text).trim()
            var wasLocked = root.locked
            root.lockKnown = code === 0 && (answer === "true" || answer === "false")
            root.locked = !root.lockKnown || answer === "true"
            if (root.locked && worker.running) {
                root.requestedStopReason = "locked"
                worker.signal(15)
            }
            if (wasLocked && !root.locked) root.lastActivity = Date.now()
            if (!root.lockKnown) {
                if (root.armed || root.testing || root.moving) root.message = "lock"
                root.pendingRound = false
                root.armed = false
            } else if (root.pendingRound) root.launchRound()
        }
    }

    Process {
        id: worker
        stdout: SplitParser { onRead: data => root.result(data) }
        onExited: function(code) {
            root.markerVisible = false
            root.lastActivity = Date.now()
            if (!root.gotResult && root.requestedStopReason) {
                root.message = root.requestedStopReason
                root.lastRun = ({event: "done", reason: root.requestedStopReason})
            } else if (!root.gotResult && code !== 0) {
                root.message = "backend"
                root.armed = false
            }
        }
    }

    ShellIpc {
        target: "mbinder.mouse-jiggler"
        function start(): void { root.start() }
        function stop(): void { root.stop() }
        function test(): void { root.preview() }
        function configure(minutes: real, size: int): bool { return root.save(minutes, size) }
        function status(): string {
            return JSON.stringify({version: "1.0.4", state: root.state, armed: root.armed, minutes: root.minutes, size: root.size,
                locked: root.locked, lockKnown: root.lockKnown, inputIdle: inputMonitor.isIdle,
                remaining: root.remaining, message: root.message, lastRun: root.lastRun,
                marker: {visible: root.markerVisible && root.moving && !root.locked,
                    screen: root.markerScreen, x: root.markerX, y: root.markerY}})
        }
    }

    Component.onCompleted: probeLock()
    Component.onDestruction: if (worker.running) worker.signal(15)
}
