import QtQuick
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Safety.js" as Safety

Panel {
    id: root
    moduleName: "mbinder.mouse-jiggler"
    manageIpc: false
    property var hostWidget: null
    property var anchorItem: null
    property var service: null
    property string formError: ""

    function syncFields() {
        if (!service || !service.ready || !root.opened) return
        minuteField.text = String(service.minutes).replace(".", Commons.I18n.language === "de" ? "," : ".")
        sizeField.text = String(service.size)
    }

    Connections {
        target: root.service
        function onReadyChanged() { root.syncFields() }
    }

    function open() {
        root.formError = ""
        root.controller.show()
        Qt.callLater(function() {
            minuteField.text = service ? String(service.minutes).replace(".", Commons.I18n.language === "de" ? "," : ".") : "1"
            sizeField.text = service ? String(service.size) : "200"
            minuteField.forceActiveFocus()
        })
    }

    function apply() {
        if (!service || !service.ready || service.changing) return false
        var minutes = Number(minuteField.text.trim().replace(",", "."))
        var size = Number(sizeField.text.trim())
        if (!Safety.validSettings(minutes, size)) {
            root.formError = strings.t("message.settings")
            return false
        }
        if (!service.save(minutes, size)) {
            root.formError = strings.t("message.save")
            return false
        }
        root.formError = ""
        return true
    }

    Translations { id: strings
        directory: Qt.resolvedUrl("i18n") }

    KeyboardPanel {
        id: popup
        anchorItem: root.anchorItem
        owner: root.hostWidget || root
        bar: root.bar
        open: root.opened
        contentWidth: fittedContentWidth(Style.space(350))
        contentHeight: fittedContentHeight(body.implicitHeight)
        focusTarget: body

        FocusScope {
            id: body
            width: parent.width
            implicitHeight: content.implicitHeight
            Keys.onEscapePressed: root.close()

            ColumnLayout {
                id: content
                width: parent.width
                spacing: Style.spacing.panelGap

                PlainText {
                    text: strings.t("title")
                    font.pixelSize: Style.font.title
                    font.bold: true
                    Layout.fillWidth: true
                }
                PlainText {
                    text: strings.t("state." + (root.service ? root.service.state : "loading"))
                    color: root.service && root.service.armed ? Commons.Color.accent : Commons.Color.muted
                    Layout.fillWidth: true
                    Accessible.role: Accessible.StaticText
                    Accessible.name: text
                }
                GridLayout {
                    columns: 2
                    columnSpacing: Style.spacing.controlGap
                    rowSpacing: Style.spacing.rowGap
                    Layout.fillWidth: true

                    PlainText { text: strings.t("minutes")
                        Layout.fillWidth: true }
                    TextField {
                        id: minuteField
                        text: "1"
                        Layout.preferredWidth: Style.space(85)
                        enabled: !!root.service && root.service.ready && !root.service.moving && !root.service.changing
                        inputMethodHints: Qt.ImhFormattedNumbersOnly
                        maximumLength: 6
                        Accessible.name: strings.t("minutes")
                        onTextEdited: root.formError = ""
                    }
                    PlainText { text: strings.t("size")
                        Layout.fillWidth: true }
                    TextField {
                        id: sizeField
                        text: "200"
                        Layout.preferredWidth: Style.space(85)
                        enabled: !!root.service && root.service.ready && !root.service.moving && !root.service.changing
                        inputMethodHints: Qt.ImhDigitsOnly
                        maximumLength: 4
                        Accessible.name: strings.t("size")
                        onTextEdited: root.formError = ""
                    }
                }
                PlainText {
                    Layout.fillWidth: true
                    text: strings.t("help")
                    color: Commons.Color.muted
                    font.pixelSize: Style.font.caption
                }
                PlainText {
                    Layout.fillWidth: true
                    visible: root.formError !== "" || !!(root.service && root.service.message)
                    text: root.formError || (root.service && root.service.message ? strings.t("message." + root.service.message) : "")
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Style.spacing.controlGap
                    Button {
                        text: Safety.sharedText(strings.t(root.service && (root.service.armed || root.service.moving || root.service.testing) ? "stop" : "start"))
                        focusable: true
                        bordered: true
                        Layout.fillWidth: true
                        enabled: !!root.service && root.service.ready && !root.service.changing
                        onClicked: {
                            if (root.service.armed || root.service.moving || root.service.testing) root.service.stop()
                            else if (root.apply()) {
                                root.service.start()
                                root.close()
                            }
                        }
                    }
                    Button {
                        text: Safety.sharedText(strings.t("test"))
                        focusable: true
                        bordered: true
                        enabled: !!root.service && root.service.ready && !root.service.changing && !root.service.moving && !root.service.testing
                        onClicked: if (root.apply()) {
                            root.service.preview()
                            root.close()
                        }
                    }
                    Button {
                        text: Safety.sharedText(strings.t("save"))
                        focusable: true
                        bordered: true
                        enabled: !!root.service && root.service.ready && !root.service.changing && !root.service.moving && !root.service.testing
                        onClicked: root.apply()
                    }
                }
            }
        }
    }
}
