import QtQuick
import qs.Commons
import qs.Ui
import "Safety.js" as Safety

BarWidget {
    id: root
    moduleName: "mbinder.mouse-jiggler"
    readonly property var directService: bar && bar.shell ? bar.shell.serviceFor(root.moduleName) : null
    property var serviceBridge: null
    readonly property var service: directService || (serviceBridge ? serviceBridge.service : null)
    readonly property bool opened: panel.opened
    readonly property bool popoutSwitchClosing: panel.popoutSwitchClosing
    readonly property real openPanelIndicatorWidth: button.labelWidth
    readonly property real openPanelIndicatorHeight: Style.space(10)

    function connectService() {
        if (directService || serviceBridge) return
        // Native file imports preserve singleton metadata for plugins outside the shell directory.
        var url = String(Qt.resolvedUrl("ServiceBridge.qml")).replace(/^qs:/, "file:")
        var component = Qt.createComponent(url)
        if (component.status === Component.Ready) serviceBridge = component.createObject(root)
        else console.warn("Mouse Jiggler connection could not load: " + component.errorString())
    }
    onDirectServiceChanged: Qt.callLater(connectService)
    Component.onCompleted: Qt.callLater(connectService)

    function open() { if (!directService && service) service.refresh()
        panel.open() }
    function close() { panel.close() }
    function toggle() { panel.toggle() }
    function closeForPopoutSwitch() { panel.closeForPopoutSwitch() }
    function syncSettings() { if (service) service.adoptSettings(settings) }
    onServiceChanged: Qt.callLater(syncSettings)
    onSettingsChanged: Qt.callLater(syncSettings)

    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight

    Translations { id: strings
        directory: Qt.resolvedUrl("i18n") }

    BarIconButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: "\uDB80\uDF7D"
        active: !!(root.service && (root.service.armed || root.service.testing || root.service.moving))
        dimmed: !active
        tooltipText: Safety.sharedText(strings.t("title") + ": " + strings.t("state." + (root.service ? root.service.state : "loading"))
            + (root.service && root.service.message ? "\n" + strings.t("message." + root.service.message) : ""))
        onPressed: function(mouseButton) {
            if (mouseButton === Qt.RightButton && root.service) root.service.stop()
            else root.toggle()
        }
    }

    JigglerPanel {
        id: panel
        bar: root.bar
        hostWidget: root
        anchorItem: button
        service: root.service
    }
}
