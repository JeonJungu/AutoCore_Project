import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: pane
    required property QtObject core
    required property QtObject theme
    required property int side
    required property string page
    readonly property var pages: [
        { key: "home", label: "홈" }, { key: "dashboard", label: "주행 정보" },
        { key: "media", label: "음악" }, { key: "phone", label: "휴대폰" },
        { key: "settings", label: "설정" }
    ]

    radius: 14
    color: theme.panel
    border.color: theme.line
    clip: true

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: pane.pages.find(entry => entry.key === pane.page).label
                font.pixelSize: 25
                font.bold: true
                color: pane.theme.text
            }
            ComboBox {
                objectName: pane.side === 0 ? "leftPagePicker" : "rightPagePicker"
                Layout.preferredWidth: 128
                model: pane.pages
                textRole: "label"
                valueRole: "key"
                currentIndex: pane.pages.findIndex(entry => entry.key === pane.page)
                onActivated: pane.core.setPane(pane.side, currentValue)
                Accessible.name: pane.side === 0 ? "왼쪽 화면 선택" : "오른쪽 화면 선택"
            }
        }
        Loader {
            Layout.fillWidth: true
            Layout.fillHeight: true
            sourceComponent: pane.page === "home" ? homePage : pane.page === "dashboard" ? dashboardPage :
                             pane.page === "media" ? mediaPage : pane.page === "phone" ? phonePage : settingsPage
        }
    }

    Component {
        id: homePage
        Item {
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width, 400)
                spacing: 12
                Label {
                    Layout.alignment: Qt.AlignHCenter
                    text: "SM5"
                    font.pixelSize: 55
                    font.bold: true
                    color: pane.theme.text
                }
                Label {
                    Layout.alignment: Qt.AlignHCenter
                    text: "차량 모델 미연결"
                    color: pane.theme.muted
                }
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 10
                    Button { text: "휴대폰"; onClicked: pane.core.setPane(pane.side, "phone") }
                    Button { text: "주행 정보"; onClicked: pane.core.setPane(pane.side, "dashboard") }
                }
            }
        }
    }

    Component {
        id: dashboardPage
        Dashboard { core: pane.core; theme: pane.theme }
    }

    Component {
        id: mediaPage
        ScrollView {
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: parent.width
                spacing: 12
                Label { text: "AUX 출력"; color: pane.theme.muted }
                Label { text: "액티브 사운드"; font.pixelSize: 21; font.bold: true; color: pane.theme.text }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Button {
                        text: "끄기"
                        checkable: true
                        checked: pane.core.soundPreset === "off"
                        onClicked: pane.core.setSoundPreset("off")
                    }
                    Repeater {
                        model: pane.core.soundPresets
                        Button {
                            required property var modelData
                            text: modelData.label
                            checkable: true
                            enabled: modelData.available
                            checked: pane.core.soundPreset === modelData.key
                            onClicked: pane.core.setSoundPreset(modelData.key)
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "시음 음량"; color: pane.theme.text }
                    Slider {
                        Layout.fillWidth: true
                        from: 0
                        to: 1
                        value: pane.core.volume
                        onMoved: pane.core.setVolume(value)
                        Accessible.name: "시음 음량"
                    }
                }
                RowLayout {
                    Button {
                        objectName: "playPreview"
                        text: "가속음 시음"
                        enabled: pane.core.soundPresets.some(preset =>
                            preset.key === pane.core.soundPreset && preset.available)
                        onClicked: pane.core.playPreview()
                    }
                    Button { text: "정지"; onClicked: pane.core.stopPreview() }
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: pane.core.audioStatus || (pane.core.soundPresets.some(preset => preset.available)
                        ? "녹음 기반 시음 · 실차 RPM 연결 전"
                        : "사용 가능한 시음 파일 없음")
                    color: pane.theme.muted
                }
            }
        }
    }

    Component {
        id: phonePage
        ColumnLayout {
            spacing: 10
            Label { text: "Apple CarPlay · Android Auto"; color: pane.theme.text; font.pixelSize: 22 }
            Label { text: "무선 수신기 미연결"; color: pane.theme.muted }
            Item { Layout.fillHeight: true }
        }
    }

    Component {
        id: settingsPage
        ScrollView {
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: parent.width
                spacing: 10
                Switch {
                    text: "야간 테마"
                    checked: pane.core.dark
                    onToggled: pane.core.setDark(checked)
                }
                Label { text: "영상 앱 · 주차 상태 미확인"; color: pane.theme.muted }
                Label { visible: pane.core.demo; text: "시험 RPM"; color: pane.theme.text }
                Slider {
                    objectName: "rpmSlider"
                    Layout.fillWidth: true
                    visible: pane.core.demo
                    from: 700
                    to: 6500
                    stepSize: 50
                    value: pane.core.telemetry.rpm || 700
                    onMoved: pane.core.setDemoRpm(Math.round(value))
                    Accessible.name: "시험 RPM"
                }
                Flow {
                    Layout.fillWidth: true
                    visible: pane.core.demo
                    spacing: 8
                    Repeater {
                        model: [3500, 4500, 5200]
                        Button {
                            required property int modelData
                            text: modelData + " RPM"
                            onClicked: pane.core.setDemoRpm(modelData)
                        }
                    }
                }
            }
        }
    }
}
