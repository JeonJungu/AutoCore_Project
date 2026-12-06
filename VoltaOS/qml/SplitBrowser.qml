import QtQuick
import VoltaApp 1.0

Rectangle {
    id: browser
    color: "#171717"
    clip: true

    required property bool opened
    required property bool compositorReady
    property var shellSurface: null
    property var waylandToplevel: null
    signal closeRequested()

    property bool failed: false
    property bool launching: false
    property bool stopping: false
    property bool hadSurface: false
    property bool initialized: false

    function startWhenReady() {
        if (!initialized || !opened || !compositorReady || launching || stopping || failed)
            return
        hadSurface = false
        launching = true
        if (!launcher.startSplitChromium()) {
            launching = false
            startupTimeout.stop()
            failed = true
        }
    }

    function stopBrowser() {
        startupTimeout.stop()
        if (launching && !stopping) {
            stopping = true
            launcher.stopSplitChromium()
        }
    }

    function openBrowser() {
        failed = false
        startupTimeout.restart()
        startWhenReady()
    }

    Component.onCompleted: {
        initialized = true
        if (opened)
            openBrowser()
    }
    onOpenedChanged: {
        if (!initialized)
            return
        if (opened)
            openBrowser()
        else
            stopBrowser()
    }
    onCompositorReadyChanged: startWhenReady()
    onShellSurfaceChanged: {
        if (opened && launching && shellSurface) {
            hadSurface = true
            startupTimeout.stop()
        }
    }

    SystemHelper {
        id: launcher
        onSplitChromiumEnded: error => {
            browser.launching = false
            if (browser.stopping) {
                browser.stopping = false
                browser.startWhenReady()
                return
            }
            startupTimeout.stop()
            if (!browser.opened)
                return
            if (error || !browser.hadSurface)
                browser.failed = true
            else
                browser.closeRequested()
        }
    }

    Timer {
        id: startupTimeout
        interval: 15000
        onTriggered: {
            browser.failed = true
            browser.stopBrowser()
        }
    }

    Rectangle {
        id: closeBar
        width: parent.width
        height: 44
        color: "#262626"
        Text {
            anchors.left: parent.left
            anchors.leftMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            text: qsTr("Chromium")
            color: "white"
        }
        Rectangle {
            id: closeButton
            anchors.right: parent.right
            width: 56; height: parent.height
            color: closeArea.pressed ? "#414141" : "transparent"
            Accessible.role: Accessible.Button
            Accessible.name: qsTr("Close browser")
            Accessible.onPressAction: browser.closeRequested()
            Text { anchors.centerIn: parent; text: "×"; color: "white"; font.pixelSize: 25 }
            MouseArea { id: closeArea; anchors.fill: parent; onClicked: browser.closeRequested() }
        }
    }

    NativeAppView {
        anchors.top: closeBar.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        visible: !browser.failed
        useDefaultSubsurfaces: true
        appLabel: qsTr("Chromium")
        shellSurface: browser.shellSurface
        waylandToplevel: browser.waylandToplevel
    }

    Column {
        visible: browser.failed
        anchors.centerIn: parent
        spacing: 12
        Text { text: qsTr("Chromium could not be opened"); color: "white" }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: retryLabel.implicitWidth + 32; height: 44; radius: 8
            color: "#333333"
            Accessible.role: Accessible.Button
            Accessible.name: retryLabel.text
            Accessible.onPressAction: browser.openBrowser()
            Text { id: retryLabel; anchors.centerIn: parent; text: qsTr("Retry"); color: "white" }
            MouseArea { anchors.fill: parent; onClicked: browser.openBrowser() }
        }
    }
}
