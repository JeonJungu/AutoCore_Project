import argparse
import os
from pathlib import Path
import sys

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from shiboken6 import delete

from .state import AutoCoreState


ROOT = Path(__file__).resolve().parent.parent


def open_window(state):
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"core": state})
    engine.load(QUrl.fromLocalFile(str(ROOT / "autocore" / "qml" / "Main.qml")))
    if not engine.rootObjects():
        raise RuntimeError("AutoCore QML did not load")
    return engine, engine.rootObjects()[0]


def main():
    parser = argparse.ArgumentParser(description="AutoCore infotainment")
    parser.add_argument("--demo", action="store_true", help="Enable simulated vehicle inputs")
    parser.add_argument("--fullscreen", action="store_true", help="Open the window fullscreen")
    parser.add_argument("--settings", type=Path, default=ROOT / ".autocore-runtime" / "ui.ini")
    parser.add_argument("--audio-dir", type=Path, default=ROOT / "assets" / "engine-sounds" / "previews")
    parser.add_argument("--intro", type=Path, default=ROOT / "assets" / "intro.mp4", help="Optional local boot movie")
    args = parser.parse_args()

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("AutoCore")
    args.settings.parent.mkdir(parents=True, exist_ok=True)
    settings = QSettings(str(args.settings.resolve()), QSettings.Format.IniFormat)
    state = AutoCoreState(args.demo, settings, args.audio_dir, args.intro)
    engine, window = open_window(state)
    if args.fullscreen:
        window.showFullScreen()
    try:
        return app.exec()
    finally:
        delete(engine)


if __name__ == "__main__":
    sys.exit(main())
