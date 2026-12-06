import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: root
    required property QtObject core
    width: 1440
    height: 540
    minimumWidth: 660
    minimumHeight: 430
    visible: true
    title: "AutoCore"
    color: theme.bg
    font.pixelSize: 17

    QtObject {
        id: theme
        readonly property color bg: root.core.dark ? "#111419" : "#ebeff4"
        readonly property color panel: root.core.dark ? "#1b2027" : "#f9fafc"
        readonly property color raised: root.core.dark ? "#242b35" : "#e3e9f0"
        readonly property color line: root.core.dark ? "#323b47" : "#cdd5df"
        readonly property color text: root.core.dark ? "#f5f7fa" : "#18232f"
        readonly property color muted: root.core.dark ? "#a4b2c1" : "#4e6072"
        readonly property color accent: root.core.dark ? "#89baff" : "#245b9b"
        readonly property color yellow: root.core.dark ? "#ffcf62" : "#915900"
        readonly property color red: root.core.dark ? "#ff7986" : "#ba293b"
    }

    palette.window: theme.bg
    palette.base: theme.panel
    palette.button: theme.raised
    palette.buttonText: theme.text
    palette.text: theme.text
    palette.windowText: theme.text
    palette.highlight: theme.accent

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            spacing: 14
            Label { text: "AutoCore"; font.pixelSize: 25; font.bold: true; color: theme.text }
            Label {
                Layout.fillWidth: true
                text: root.core.demo ? "차량 신호 시뮬레이션" : "차량 신호 미연결"
                color: theme.muted
                elide: Text.ElideRight
            }
            Button {
                objectName: "simulateReverse"
                visible: root.core.demo
                text: "후진 시험"
                onClicked: root.core.setDemoReverse(true)
            }
            Button {
                objectName: "splitToggle"
                text: root.core.split ? "전체 화면" : "분할 화면"
                onClicked: root.core.setSplit(!root.core.split)
            }
        }

        SplitView {
            id: panes
            objectName: "panes"
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal
            readonly property real paneWidth: Math.max(1, width - 16)

            function restoreRatio() {
                if (root.core.split && !resizing)
                    left.SplitView.preferredWidth = paneWidth * root.core.splitRatio
            }

            onWidthChanged: Qt.callLater(restoreRatio)
            onResizingChanged: {
                if (!resizing && root.core.split)
                    root.core.setSplitRatio(left.width / paneWidth)
            }
            Component.onCompleted: Qt.callLater(restoreRatio)
            Connections {
                target: root.core
                function onLayoutChanged() { Qt.callLater(panes.restoreRatio) }
            }

            handle: Rectangle {
                id: divider
                implicitWidth: 16
                color: theme.bg
                Rectangle {
                    anchors.centerIn: parent
                    width: 4
                    height: 42
                    radius: 2
                    color: divider.SplitHandle.pressed ? theme.accent : theme.line
                }
            }

            PaneView {
                id: left
                objectName: "leftPane"
                SplitView.fillWidth: !root.core.split
                SplitView.minimumWidth: 295
                core: root.core
                theme: theme
                side: 0
                page: root.core.leftPane
            }
            PaneView {
                objectName: "rightPane"
                visible: root.core.split
                SplitView.fillWidth: root.core.split
                SplitView.minimumWidth: 295
                core: root.core
                theme: theme
                side: 1
                page: root.core.rightPane
            }
        }
    }

    Rectangle {
        objectName: "reverseOverlay"
        anchors.fill: parent
        z: 10
        color: "#0b0e13"
        visible: root.core.reversing
        MouseArea { anchors.fill: parent }
        Column {
            anchors.centerIn: parent
            spacing: 16
            Label {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "후방카메라"
                color: "#f5f7fa"
                font.pixelSize: 34
            }
            Label {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "후진 시험 · 실제 영상 미연결"
                color: "#b3bfcb"
            }
            Button {
                objectName: "endReverse"
                anchors.horizontalCenter: parent.horizontalCenter
                text: "후진 시험 종료"
                visible: root.core.demo
                onClicked: root.core.setDemoReverse(false)
            }
        }
    }

    Loader {
        id: intro
        objectName: "introLoader"
        anchors.fill: parent
        z: 9
        active: false

        function finishIntro() {
            active = false
        }

        Component.onCompleted: {
            if (root.core.introSource.toString().length > 0 && !root.core.reversing) {
                setSource("IntroView.qml", { movie: root.core.introSource })
                active = true
            }
        }
        onLoaded: item.finished.connect(finishIntro)
        onStatusChanged: if (status === Loader.Error) Qt.callLater(finishIntro)
        Connections {
            target: root.core
            function onReverseChanged() { if (root.core.reversing) intro.finishIntro() }
        }
    }

    Shortcut {
        sequence: "Escape"
        onActivated: {
            if (root.core.reversing && root.core.demo)
                root.core.setDemoReverse(false)
            else if (intro.active)
                intro.finishIntro()
            else if (root.visibility === Window.FullScreen)
                root.showNormal()
        }
    }
}
