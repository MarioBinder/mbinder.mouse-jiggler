import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.Commons

PanelWindow {
    id: root
    required property var modelData
    required property var service
    screen: modelData
    visible: !!service && service.moving && service.markerVisible && !service.locked
        && modelData.name === service.markerScreen
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "mouse-jiggler-marker"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }
    // Visual feedback for a hidden remote cursor. Never intercept mouse or keyboard input.
    mask: Region {}

    Rectangle {
        x: root.service.markerX - width / 2
        y: root.service.markerY - height / 2
        width: Style.space(28)
        height: width
        radius: width / 2
        color: "transparent"
        border.width: Style.space(5)
        border.color: Color.background
        Rectangle {
            anchors.centerIn: parent
            width: parent.width - Style.space(4)
            height: width
            radius: width / 2
            color: "transparent"
            border.width: Style.space(2)
            border.color: Color.accent
        }
        Rectangle {
            anchors.centerIn: parent
            width: Style.space(4)
            height: width
            radius: width / 2
            color: Color.foreground
        }
    }
}
