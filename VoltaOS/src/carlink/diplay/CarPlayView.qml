import QtQuick
import QtMultimedia

Rectangle {
    color: "black"
    focus: true
    Keys.onEscapePressed: Qt.quit()

    VideoOutput {
        id: output
        anchors.fill: parent
        fillMode: VideoOutput.PreserveAspectFit
        Component.onCompleted: carPlayChannel.attachVideoSink(videoSink)
    }

    MouseArea {
        id: touchArea
        anchors.fill: output
        acceptedButtons: Qt.LeftButton
        property bool forwarding: false
        property point last: Qt.point(0, 0)

        function send(action, x, y) {
            const rect = output.contentRect
            if (rect.width <= 0 || rect.height <= 0)
                return
            last = Qt.point((x - rect.x) / rect.width, (y - rect.y) / rect.height)
            carPlayChannel.touch(action, last.x, last.y)
        }

        onPressed: mouse => {
            const rect = output.contentRect
            forwarding = rect.width > 0 && rect.height > 0 &&
                mouse.x >= rect.x && mouse.x <= rect.x + rect.width &&
                mouse.y >= rect.y && mouse.y <= rect.y + rect.height
            if (forwarding)
                send(0, mouse.x, mouse.y)
        }
        onPositionChanged: mouse => {
            if (forwarding)
                send(2, mouse.x, mouse.y)
        }
        onReleased: mouse => {
            if (forwarding)
                send(1, mouse.x, mouse.y)
            forwarding = false
        }
        onCanceled: {
            if (forwarding)
                carPlayChannel.touch(1, last.x, last.y)
            forwarding = false
        }
    }
}
