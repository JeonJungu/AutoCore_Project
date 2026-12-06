# AutoCore

Raspberry Pi 4에서 실행하는 SM5 인포테인먼트. 현재 빌드는 Qt Quick 화면과 차량 입력 시뮬레이션을 제공한다. 전체 진행 계획은 [AUTOCORE_PLAN.md](AUTOCORE_PLAN.md)에 있다.

## 실행

Python 3.11 이상과 PySide6가 필요하다. 이 폴더에서 실행한다.

```powershell
python -m autocore --demo
```

오른쪽 선택 메뉴에서 주행 정보, 왼쪽에서 설정을 고르면 시험 RPM으로 점멸 기준을 확인할 수 있다. 상단의 후진 시험으로 화면 전환과 복귀를 확인한다. 차량 입력이 없는 실제 실행에서는 `--demo`를 빼고 Pi에서 창을 꽉 채우려면 `--fullscreen`을 붙인다.

```sh
python3 -m autocore --fullscreen
```

오디오 팩 파일을 확보한 환경에서는 `python -m autocore.sound assets/engine-sounds`를 실행해 시음 WAV를 만든다. 음악 화면에서 프리셋과 시음 음량을 선택한다. 실행 중 실차 RPM에 따라 재생하는 기능은 아직 연동하지 않았다.

## 부팅 영상

Windows에서 확인할 때 `python -m autocore --intro "C:/경로/intro.mp4"`로 실행한다. Pi에 배포된 자동 시작은 `~/.config/autocore/intro.mp4`가 있는 경우 해당 영상을 전체 화면으로 재생한다. 영상이 끝나거나 후진 전환이 시작되면 홈 화면으로 넘어간다. Pi의 Qt Multimedia QML 모듈이 필요하다. 실제 차량 모델 영상은 별도 자산으로 추가한다.
