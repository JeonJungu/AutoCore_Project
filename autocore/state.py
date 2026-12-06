from pathlib import Path

from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl


DEFAULT_PANES = ("home", "dashboard")
PAGES = frozenset((*DEFAULT_PANES, "media", "phone", "settings"))
PRESETS = (
    {"key": "765lt", "label": "765LT V8"},
    {"key": "temerario", "label": "Temerario V8"},
)


def rpm_warning(rpm):
    if rpm is None:
        return "unavailable"
    if rpm > 5000:
        return "red"
    if rpm > 4000:
        return "yellow"
    return "normal"


class AutoCoreState(QObject):
    layoutChanged = Signal()
    telemetryChanged = Signal()
    reverseChanged = Signal()
    audioChanged = Signal()
    themeChanged = Signal()

    def __init__(self, demo=False, settings=None, audio_dir=None, intro=None):
        super().__init__()
        self._demo = demo
        self._settings = settings
        self._audio_dir = Path(audio_dir) if audio_dir else None
        self._intro = Path(intro) if intro else None
        self._left = self._read("left", DEFAULT_PANES[0], str)
        self._right = self._read("right", DEFAULT_PANES[1], str)
        if self._left not in PAGES or self._right not in PAGES or self._left == self._right:
            self._left, self._right = DEFAULT_PANES
        self._split = self._read("split", True, bool)
        self._ratio = self._clamp_ratio(self._read("ratio", 0.48, float))
        self._dark = self._read("dark", True, bool)
        self._reverse = False
        self._rpm = 2400 if demo else None
        self._preset = self._read("preset", "off", str)
        if self._preset not in ("off", *(item["key"] for item in PRESETS)):
            self._preset = "off"
        self._volume = max(0.0, min(1.0, self._read("volume", 0.35, float)))
        self._status = ""
        self._player = None
        self._audio = None

    def _read(self, key, default, value_type):
        return self._settings.value(key, default, type=value_type) if self._settings else default

    def _write(self, key, value):
        if self._settings:
            self._settings.setValue(key, value)

    @staticmethod
    def _clamp_ratio(value):
        return max(0.32, min(0.68, value))

    @Property(bool, constant=True)
    def demo(self):
        return self._demo

    @Property(QUrl, constant=True)
    def introSource(self):
        if self._intro is not None and self._intro.is_file():
            return QUrl.fromLocalFile(str(self._intro.resolve()))
        return QUrl()

    @Property(str, notify=layoutChanged)
    def leftPane(self):
        return self._left

    @Property(str, notify=layoutChanged)
    def rightPane(self):
        return self._right

    @Property(bool, notify=layoutChanged)
    def split(self):
        return self._split

    @Property(float, notify=layoutChanged)
    def splitRatio(self):
        return self._ratio

    @Property(bool, notify=themeChanged)
    def dark(self):
        return self._dark

    @Property(bool, notify=reverseChanged)
    def reversing(self):
        return self._reverse

    @Property("QVariantMap", notify=telemetryChanged)
    def telemetry(self):
        values = {"rpm": self._rpm, "warning": rpm_warning(self._rpm)}
        if self._rpm is not None and self._demo:
            pedal = round(max(0, min(90, (self._rpm - 850) / 64)))
            values.update(coolant=91, speed=0, pedal=pedal, throttle=round(4 + pedal * 0.82), load=round(16 + pedal * 0.85))
        return values

    @Property("QVariantList", constant=True)
    def soundPresets(self):
        return [
            dict(item, available=self._preview_file(item["key"]) is not None)
            for item in PRESETS
        ]

    @Property(str, notify=audioChanged)
    def soundPreset(self):
        return self._preset

    @Property(float, notify=audioChanged)
    def volume(self):
        return self._volume

    @Property(str, notify=audioChanged)
    def audioStatus(self):
        return self._status

    @Slot(int, str)
    def setPane(self, side, page):
        if side not in (0, 1) or page not in PAGES:
            return
        left, right = self._left, self._right
        if side == 0:
            self._left, self._right = page, left if page == right else right
        else:
            self._left, self._right = right if page == left else left, page
        if (self._left, self._right) != (left, right):
            self._write("left", self._left)
            self._write("right", self._right)
            self.layoutChanged.emit()

    @Slot(bool)
    def setSplit(self, split):
        if split != self._split:
            self._split = split
            self._write("split", split)
            self.layoutChanged.emit()

    @Slot(float)
    def setSplitRatio(self, ratio):
        if not 0.0 < ratio < 1.0:
            return
        ratio = self._clamp_ratio(ratio)
        if abs(ratio - self._ratio) >= 0.002:
            self._ratio = ratio
            self._write("ratio", ratio)
            self.layoutChanged.emit()

    @Slot(bool)
    def setDark(self, dark):
        if dark != self._dark:
            self._dark = dark
            self._write("dark", dark)
            self.themeChanged.emit()

    @Slot(int)
    def setDemoRpm(self, rpm):
        if self._demo:
            rpm = max(0, min(6500, rpm))
            if rpm != self._rpm:
                self._rpm = rpm
                self.telemetryChanged.emit()

    @Slot(bool)
    def setDemoReverse(self, reverse):
        if self._demo and bool(reverse) != self._reverse:
            self._reverse = bool(reverse)
            if reverse:
                self.stopPreview()
            self.reverseChanged.emit()

    def _preview_file(self, key):
        path = self._audio_dir / (key + ".wav") if self._audio_dir is not None else None
        return path if path is not None and path.is_file() else None

    @Slot(str)
    def setSoundPreset(self, key):
        if key != "off" and key not in (item["key"] for item in PRESETS):
            return
        if key != self._preset:
            self.stopPreview()
            self._preset = key
            self._write("preset", key)
            self.audioChanged.emit()

    @Slot(float)
    def setVolume(self, volume):
        if not 0.0 <= volume <= 1.0:
            return
        self._volume = volume
        if self._audio is not None:
            self._audio.setVolume(volume)
        self._write("volume", volume)
        self.audioChanged.emit()

    @Slot()
    def playPreview(self):
        if self._reverse:
            return
        path = self._preview_file(self._preset)
        if path is None:
            self._set_status("선택한 시음 파일을 찾을 수 없음")
            return
        if self._player is None:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

            self._audio = QAudioOutput(self)
            self._audio.setVolume(self._volume)
            self._player = QMediaPlayer(self)
            self._player.setAudioOutput(self._audio)
            self._player.errorOccurred.connect(lambda _, message: self._set_status(f"재생 오류 · {message}"))
            self._player.mediaStatusChanged.connect(
                lambda status: self._set_status("") if status == QMediaPlayer.MediaStatus.EndOfMedia else None
            )
        self._player.setSource(QUrl.fromLocalFile(str(path.resolve())))
        self._player.setPosition(0)
        self._player.play()
        if not self._player.error():
            self._set_status("가속음 시음 중")

    @Slot()
    def stopPreview(self):
        if self._player is not None:
            self._player.stop()
        self._set_status("")

    def _set_status(self, status):
        if status != self._status:
            self._status = status
            self.audioChanged.emit()
