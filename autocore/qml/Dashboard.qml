import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: dash
    required property QtObject core
    required property QtObject theme
    readonly property var dataValues: core.telemetry
    readonly property bool compact: width < 540
    readonly property bool shortView: height < 315
    readonly property bool rpmAvailable: dataValues.rpm !== null && dataValues.rpm !== undefined
    readonly property bool alert: dataValues.warning === "yellow" || dataValues.warning === "red"
    property int category: 0

    function valueText(value, unit) {
        return value === null || value === undefined ? "—" : String(value) + unit
    }

    component Metric: Rectangle {
        id: metric
        required property string title
        required property string reading
        readonly property int gap: dash.compact ? 9 : 13
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 140
        Layout.preferredHeight: dash.shortView ? 68 : 86
        color: dash.theme.raised
        radius: 10
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: metric.gap
            spacing: 4
            Label {
                Layout.fillWidth: true
                text: metric.title
                color: dash.theme.muted
                elide: Text.ElideRight
                font.pixelSize: 14
            }
            Label {
                Layout.fillWidth: true
                text: metric.reading
                color: dash.theme.text
                elide: Text.ElideRight
                font.pixelSize: dash.compact ? 22 : 31
                font.bold: true
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            Repeater {
                model: ["엔진", "변속기", "제동·안정성"]
                Button {
                    required property int index
                    required property string modelData
                    text: modelData
                    font.pixelSize: dash.compact ? 13 : 16
                    checkable: true
                    checked: dash.category === index
                    onClicked: dash.category = index
                }
            }
            Item { Layout.fillWidth: true }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: dash.category === 0
            spacing: dash.shortView ? 6 : 10
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Label {
                    objectName: "rpmText"
                    text: dash.rpmAvailable ? Number(dash.dataValues.rpm).toLocaleString(Qt.locale("ko_KR"), "f", 0) : "—"
                    color: dash.theme.text
                    font.pixelSize: dash.shortView ? 36 : 48
                    font.bold: true
                }
                Label { text: "RPM"; color: dash.theme.muted; font.pixelSize: 15 }
                Item { Layout.fillWidth: true }
                Label {
                    text: dash.dataValues.warning === "red" ? "고회전 경고" : dash.alert ? "고회전 주의" : ""
                    color: dash.dataValues.warning === "red" ? dash.theme.red : dash.theme.yellow
                    font.pixelSize: 14
                }
            }

            Rectangle {
                id: track
                Layout.fillWidth: true
                Layout.preferredHeight: 17
                radius: 5
                clip: true
                color: dash.theme.raised
                Rectangle {
                    id: fill
                    objectName: "rpmFill"
                    width: dash.rpmAvailable ? track.width * Math.min(1, dash.dataValues.rpm / 6500) : 0
                    height: parent.height
                    color: dash.dataValues.warning === "red" ? dash.theme.red :
                           dash.dataValues.warning === "yellow" ? dash.theme.yellow : dash.theme.accent
                    radius: track.radius
                    SequentialAnimation on opacity {
                        running: dash.alert
                        loops: Animation.Infinite
                        NumberAnimation { from: 1; to: 0.35; duration: 500 }
                        NumberAnimation { from: 0.35; to: 1; duration: 500 }
                        onStopped: fill.opacity = 1
                    }
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 16
                Repeater {
                    model: dash.compact ? [0, 2000, 4000, 6500] : [0, 1000, 2000, 3000, 4000, 5000, 6000, 6500]
                    Label {
                        required property int modelData
                        text: Number(modelData).toLocaleString(Qt.locale("ko_KR"), "f", 0)
                        font.pixelSize: 12
                        color: dash.theme.muted
                        x: Math.max(0, Math.min(parent.width - width, parent.width * modelData / 6500 - width / 2))
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: dash.compact ? 6 : 10
                Metric { title: "냉각수"; reading: dash.valueText(dash.dataValues.coolant, " °C") }
                Metric { title: "가속 페달"; visible: dash.compact; reading: dash.valueText(dash.dataValues.pedal, " %") }
                Rectangle {
                    visible: !dash.compact
                    Layout.fillWidth: true
                    Layout.preferredWidth: 220
                    Layout.preferredHeight: dash.shortView ? 68 : 86
                    radius: 10
                    color: dash.theme.raised
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 5
                        RowLayout {
                            Label { Layout.fillWidth: true; text: "가속 페달"; color: dash.theme.muted; font.pixelSize: 14 }
                            Label { text: dash.valueText(dash.dataValues.pedal, " %"); color: dash.theme.text; font.bold: true }
                        }
                        RowLayout {
                            Label { Layout.fillWidth: true; text: "스로틀 밸브"; color: dash.theme.muted; font.pixelSize: 14 }
                            Label { text: dash.valueText(dash.dataValues.throttle, " %"); color: dash.theme.text; font.bold: true }
                        }
                    }
                }
                Metric { title: "엔진 부하"; reading: dash.valueText(dash.dataValues.load, " %") }
            }
            Label {
                visible: !dash.compact && !dash.shortView
                text: "토크 —          연료 분사량 —"
                color: dash.theme.muted
                font.pixelSize: 14
            }
            Item { Layout.fillHeight: true }
        }

        Label {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: dash.category !== 0
            text: "차량 신호 미수신"
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            color: dash.theme.muted
        }
    }
}
