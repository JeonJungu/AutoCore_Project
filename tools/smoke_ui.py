"""Check the native window, safe mode, simulated alerts, and rear-view priority."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtCore import QEventLoop, QObject, QSettings, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtQuick import QQuickWindow
from shiboken6 import delete

from autocore.__main__ import ROOT, open_window
from autocore.state import AutoCoreState, rpm_warning


def settle(milliseconds):
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def main():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([])
    if sys.platform == "win32" and "WINDIR" in os.environ:
        font_path = Path(os.environ["WINDIR"]) / "Fonts" / "malgun.ttf"
        if font_path.is_file():
            font_id = QFontDatabase.addApplicationFont(str(font_path))
            if font_id >= 0:
                app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0]))
    safe = AutoCoreState()
    safe.setDemoRpm(5200)
    safe.setDemoReverse(True)
    assert safe.telemetry["rpm"] is None and not safe.reversing
    assert [rpm_warning(value) for value in (4000, 4001, 5000, 5001)] == ["normal", "yellow", "yellow", "red"]

    with TemporaryDirectory() as temporary:
        settings = QSettings(str(Path(temporary) / "ui.ini"), QSettings.Format.IniFormat)
        intro = Path(sys.argv[2]) if len(sys.argv) > 2 else None
        state = AutoCoreState(True, settings, ROOT / "assets" / "engine-sounds" / "previews", intro)
        engine, window = open_window(state)
        window.resize(1920, 720)
        settle(120)
        assert window.isVisible() and window.width() == 1920 and window.height() == 720
        right = window.findChild(QObject, "rightPane")
        left = window.findChild(QObject, "leftPane")
        overlay = window.findChild(QObject, "reverseOverlay")
        assert right.property("visible") and not overlay.property("visible")
        intro_loader = window.findChild(QObject, "introLoader")
        assert intro_loader.property("active") == (intro is not None)
        if intro is not None:
            state.setDemoReverse(True)
            settle(40)
            assert not intro_loader.property("active") and overlay.property("visible")
            state.setDemoReverse(False)
            settle(40)

        original_width = left.property("width")
        state.setSplitRatio(0.61)
        settle(100)
        assert left.property("width") > original_width + 100
        state.setSplit(False)
        settle(40)
        assert not right.property("visible")
        state.setSplit(True)
        settle(40)
        assert right.property("visible")

        for rpm, expected_color in ((4000, "#89baff"), (4500, "#ffcf62"), (5200, "#ff7986")):
            state.setDemoRpm(rpm)
            settle(30)
            assert window.findChild(QObject, "rpmFill").property("color").name() == expected_color

        state.setPane(0, "media")
        state.setDemoReverse(True)
        settle(30)
        assert overlay.property("visible")
        state.setDemoReverse(False)
        settle(30)
        assert not overlay.property("visible") and state.leftPane == "media" and state.rightPane == "dashboard"
        assert state.splitRatio == 0.61
        assert any(preset["key"] == "765lt" and preset["available"] for preset in state.soundPresets)
        state.setSoundPreset("765lt")
        state.setDark(False)
        settings.sync()
        restored = AutoCoreState(True, settings)
        assert restored.leftPane == "media" and not restored.dark
        assert restored.splitRatio == 0.61 and restored.soundPreset == "765lt"
        if len(sys.argv) > 1:
            state.setDark(True)
            settle(150)
            assert isinstance(window, QQuickWindow) and window.grabWindow().save(sys.argv[1])
        window.close()
        delete(engine)
    print("1920x720, split layout, RPM thresholds, reverse restoration, sound resources and settings verified")


if __name__ == "__main__":
    main()
