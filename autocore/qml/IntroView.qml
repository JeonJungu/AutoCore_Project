import QtQuick
import QtQuick.Controls
import QtMultimedia

Rectangle {
    id: intro
    required property url movie
    signal finished()
    color: "#0b0e13"

    MouseArea { anchors.fill: parent }
    VideoOutput { id: video; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectFit }
    MediaPlayer {
        id: player
        source: intro.movie
        autoPlay: true
        videoOutput: video
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.EndOfMedia || mediaStatus === MediaPlayer.InvalidMedia)
                Qt.callLater(intro.finished)
        }
        onErrorOccurred: Qt.callLater(intro.finished)
    }
    Timer {
        interval: 6000
        running: player.playbackState !== MediaPlayer.PlayingState
        onTriggered: intro.finished()
    }
    Button {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 16
        text: "건너뛰기"
        onClicked: intro.finished()
    }
}
