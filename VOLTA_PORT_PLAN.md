# AutoCore의 VoltaOS 이식 계획

대상은 Raspberry Pi 4B 4GB, Raspberry Pi OS Lite 64비트, HDMI 1920×720 디스플레이, USB 터치다. 기준 소스는 [VoltaOS GPL-3.0 원본](https://github.com/Omardigio/VoltaOS/tree/2e573ec907dbcd765e69fa93716909166c00caee)이다. 기존 AutoCore 코드와 차량 기록은 작업 참고 자료로 보존한다.

## 소스와 의존성

| 구성 | 소스에서 확인한 점 | 이식 및 확인 방법 |
| --- | --- | --- |
| Qt Quick, Quick3D, QML | CMake는 Qt 6.5 이상을 요구한다. 번들 제작 환경은 Qt 6.11.1이다. 대다수 UI 로직은 CPU 명령어에 독립적이다. | Debian 13의 ARM64 Qt 6.8 계열로 먼저 빌드한다. C++ API와 QML 플러그인 설치 차이는 빌드와 첫 프레임 실행에서 확인한다. Qt Quick 및 3D 애니메이션을 비교 기준으로 보존한다. |
| MapLibre | 포함된 Qt Location 플러그인과 라이브러리는 x86-64·Qt 6.11.1용이다. `main.cpp`는 번들 파일을 먼저 읽는다. 지도 타일 및 길찾기는 외부 서비스에 의존한다. | 번들 아키텍처를 확인하고 맞는 파일만 읽도록 한다. 동일 계열 [MapLibre 소스](https://github.com/maplibre/maplibre-native-qt)를 설치한 Qt와 같은 버전으로 빌드해 QML과 지도를 검증한다. 현행 타일 캐시와 오프라인 경로 탐색은 별도 기능이다. |
| Qt WebEngine 및 앱 | ARM64 Debian 패키지가 있다. 브라우저, 미디어 서비스, Qt Wayland 컴포지터가 각각 의존성을 추가한다. | 상위 UI를 먼저 실행한다. 실제 화면의 전환과 메모리를 측정해 필요한 기능은 유지하고 무거운 컴포넌트를 필요할 때 띄운다. 스트리밍과 DRM 호환성은 각각 검증한다. |
| Wayland, X11 및 게임 | `main.cpp`의 기본 QPA는 `xcb`다. 원본은 화면 키보드 때문에 XWayland를 사용하며 내부 컴포지터를 Firefox·게임에 활용한다. Arcade 실행 스크립트는 Wine과 x86-64 게임 경로를 참조한다. | Lite에서 KMS + 단일 앱 Wayland 환경으로 검증한다. 네이티브 Wayland에서 키보드가 동작하는지 확인하고 필요하면 기존 XWayland 경로로 기준점을 잡는다. 기준 계측 뒤 Arcade·Toybox와 게임 실행 자원 및 서비스를 제외한다. |
| Python 서비스 및 오디오 | Flask 기반 지도 프록시와 네트워크/전화 서비스 등이 시작되며, 로컬 음악·Spotify·YouTube Music 등은 별도 프로세스를 쓴다. `main.cpp`의 Python 실행 경로는 `/usr/bin/python3`에 고정되어 있다. | 배포판 모듈 또는 전용 venv를 사용하고 실행 경로를 검증한다. 서비스 기동 시간, 메모리, 의존성 및 실패 후 재시도 동작을 측정한다. 기본 음원은 순정 AUX로 보내고 Pi 볼륨과 차량 볼륨을 구분한다. |
| 패키징 및 업데이트 | AppImage 스크립트와 인앱 업데이트 자산 필터가 x86-64용이다. | Lite에 ARM64 소스 빌드를 배포한다. 추후 ARM64 업데이트를 배포하기 전에는 잘못된 아키텍처의 업데이트를 선택할 수 없게 한다. |
| 휴대폰 연동 | CarPlay는 USB Carlinkit 백엔드를 사용한다. 네이티브 Android Auto 코드도 있지만 공개 체크아웃에 빌드 시 요구하는 키가 없다. 무선 Android Auto의 자동 접속 단계는 원본 문서상 미완성이다. | 네이티브 모듈의 별도 런타임 인증 경로를 유지하면서 공개 소스만으로 기본 UI를 빌드한다. CarPlay/Android Auto 세션 통과 여부는 빌드 성공과 별도로 기록한다. |

## 단계와 통과 기준

1. **ARM64 소스 분석 및 빌드 준비**. 대상 OS·Qt·커널 정보를 기록한다. 라이브러리의 ELF 아키텍처와 Qt 버전을 대조한다. 깨끗한 체크아웃을 대상으로 CMake 구성과 Release 링크를 검증한다.
2. **Pi에서 기준 UI 실행**. 실제 HDMI에서 홈, 설정, 3D, 지도와 뒤로 가기 전환을 확인한다. `FIRST FRAME` 로그로 성립 여부를 교차 확인한다. SSH에서 로그 수집은 가능하며, 화면 표시와 USB 터치 위치는 패널을 연결해 확인한다.
3. **Pi 기준 계측**. 동일 전원·저장장치·밝기에서 콜드 부팅 5회 이상을 기록한다. 전원 인가→첫 화면, 첫 화면→터치 응답, 음악 재생 가능 시점을 분리한다. 홈·3D·지도·음악·휴대폰 투영에서 프로세스와 서비스 CPU, RAM/PSS, 프레임 시간과 드롭을 수집한다. V3D 렌더러와 영상 디코더를 따로 확인하며, GPU 부하율은 장치가 제공하는 카운터로 측정할 수 있을 때 기록한다. 시스템 로그의 부팅 시간은 전원 인가 시각부터 잰 외부 계측과 함께 기록한다.
4. **경량화**. Arcade·게임 자원과 서비스, 사용하지 않는 시작 프로세스를 줄인 후 3단계와 같은 조건으로 재측정한다. 화면 효과와 3D의 프레임 시간이 병목이면 렌더 해상도, 그림자, 로딩 시점을 먼저 조정한다. 소프트웨어 H.264 디코딩과 CPU 프레임 복사가 병목일 경우 실제로 제공되는 V4L2 디코더 경로를 일반 경로와 비교한다.
5. **1920×720 레이아웃**. `Main.qml`의 가로 폭만 쓰는 배율식을 검증 대상으로 삼는다. 세로 높이로 도크·문자·터치 영역을 잡고, 가로 여유를 3D/차량 상태와 지도·미디어·투영 패널에 배분한다. 가변 분할과 패널 최소 폭, 키보드, 팝업, 화면 모서리의 터치를 검사한다. 16:9 투영은 1280×720으로 표시하면 나머지 640px을 차량 정보에 쓸 수 있다. 투영 경계와 터치 좌표에는 같은 변환을 적용한다. 실물 화면의 EDID와 USB HID를 확인한 뒤 표시 모드를 고정한다.
6. **전용 부팅**. 상시 데스크톱을 띄우지 않는 KMS/Wayland 세션으로 자동 실행한다. 펌웨어 무지개 화면은 `disable_splash`로 제어하고, 커널 화면 로고와 VT 로그/로그인 프롬프트는 부팅 인수 및 서비스 설정을 점검해 숨긴다. 앱과 부트 스플래시 사이의 DRM/KMS 인계와 블랙아웃을 실제 화면으로 검증한다. 사용자 로고가 오기 전에는 검은 배경을 유지한다. 앱이 표시한 첫 프레임과 입력 준비를 확인한 뒤 스플래시를 종료한다. 장애 시 SSH와 서비스 로그를 통해 되돌린다. [Raspberry Pi 부팅 설정](https://www.raspberrypi.com/documentation/computers/config_txt.html)
7. **동글 없는 무선 CarPlay**. 기존 LS800T의 DiPlay 버전, 패키지 ID와 Android 버전을 대조한다. 재사용 가능한 코드와 자산의 라이선스를 검토하고 아래 검증 순서를 따른다.
8. **N-TRIP과 순정 AUX**. 원본 내비의 물리 버튼 동작과 트립 USB 캡처를 대조해 볼륨·리모컨·톤 수신을 반복 검증한다. 첫 통합은 수신 전용으로 하고, 연결 또는 감시 과정에서 예상치 못한 차량 송신이 없는지 확인한다.
9. **후방카메라와 CAN/OBD**. 영상 규격 및 후진 신호 출처를 식별한 뒤 V4L2 캡처를 통해 후방 화면을 오버레이하고, 후진 해제 시 이전 화면으로 복귀하는지 검증한다. 소프트웨어 전환은 Pi 부팅 전이나 앱 정지 상태에서 영상이 없으므로 실차 판단에 포함한다. CAN은 벤치 검증 후 하드웨어 수신 전용으로만 연결한다. 요청을 보내야 나오는 OBD PID는 수신 전용 초기 단계에서 표시 가능한 값으로 간주하지 않는다.

### 남은 작업을 보고하는 기준

작업별 적용·검증 결과를 먼저 기록하고, 보고 마지막에 아래 표에 해당하는 남은 항목을 한곳에 모은다. 실제 장치에서 확인한 상태와 빌드 또는 격리 시험을 마친 상태를 구분한다.

| 항목 | 남은 작업 |
| --- | --- |
| 배포 | 수정할 때마다 실행 중인 빌드와 디스크에 저장된 빌드를 대조한다. 설정 재부팅 버튼은 실물에서 확인했다. |
| 브라우저와 영상 | Theater의 웹 재생을 기준으로 1920×720 드래그 스크롤, 페이지 지연, 영상과 조작창의 합성 지연을 검증한다. 별도 플레이어 없이 브라우저 내부에서 재생을 완료하는 것이 목표다. OTT·DRM 서비스는 각각 확인한다. |
| 오디오와 순정 조작 | 미리 조회하지 않은 YouTube Music 곡의 선택→첫 오디오 시간을 기준으로 전송 시작 경로를 비교한다. AUX 실차 좌우 출력과 순정 볼륨의 표시, Bass/Treble/Balance/Fader 명령 및 순정 앰프 응답을 검증한다. |
| 오프라인 지도와 GPS | 국내 OSM 타일·스타일을 로컬에 연결한다. GPS 위치와 인터넷 없이 지도 이동을 검증한 뒤, 목적지 검색과 길찾기를 같은 조건에서 시험한다. |
| 휴대폰 투영과 Bluetooth | 무선 CarPlay·Android Auto의 최초 연결, 재연결, 터치, AUX 오디오, 통화·마이크, 휴대폰 우선순위를 기기별로 확인한다. |
| N-TRIP·후방카메라·CAN | 핫스팟 SSH로 USB 수신을 기록하고 순정 화면과 대조한다. 후진 트리거와 영상 전환을 측정한다. CAN/OBD는 수신 전용 벤치 시험 뒤 실차에 적용하며 확인된 신호만 차량 화면과 대시보드에 연결한다. |
| 차량용 최적화 | 실제 화면과 USB 터치로 해상도·야간 밝기·부팅 애니메이션을 점검한다. 충분한 전원, 안전 종료, 온도와 부팅 시간도 확인한다. |
| 확장 기능 | 차종 3D 표시, RPM 다단 표시·차량 정보 대시보드, AUX에 섞는 차량 RPM 연동 엔진음, 차선이탈 경고는 입력 신호와 실차 시험에 맞춰 진행한다. |

사용자가 이번 작업에서 보류한 항목이다.

- 시스템 언어 선택 목록에 한국어 추가
- CarPlay 엔진 교체
- SM5 L43 3D 모델 추가
- 왼쪽 아래 차량 설정 버튼의 아이콘을 SM5 L43 실루엣으로 교체

실물 화면에서 확인을 마친 항목은 설정의 Pi 재부팅 버튼과 분할 화면의 글자·이미지 깨짐이다. 분할 화면은 드래그 스크롤과 페이지 지연을 이어서 확인한다.

### 웹 재생 병목 조사

- Theater의 별도 플레이어 실행과 전용 버튼을 제거한 빌드가 2026-12-04 17:16 KST에 시작됐고, Pi 4에서 실행 중임을 확인했다. 영상과 조작창은 내장 브라우저에 표시된다.
- 빌드 완료 뒤 Pi의 1920×720 격리 Wayland 환경에서 동일한 로컬 H.264 1080p60 샘플은 300개 중 조작창 미표시 139개, DOM 조작창 표시 151개가 누락됐다. 1080p60의 WebEngine 경로에서는 조작창이 없어도 누락이 있었다. 현재 Qt WebEngine 6.8.2에 브라우저 영상 하드웨어 디코딩을 허용하는 플래그만 바꾼 시험은 개선을 입증하지 못했다.
- Pi OS Chromium에서 구글/네이버의 첫 응답은 1.187/0.159초, 로드 완료는 10.465/2.753초였다. 해당 로드 동안 50ms 이상 걸린 메인 스레드 작업의 누적 시간은 7.119/1.713초였다. 같은 장치에서 측정한 단일 시험이며 광고, 계정, 캐시 상태에 따라 달라질 수 있다.

2026-12-04에 Pi 4의 실제 HDMI 1920×1080·60Hz에서 네트워크를 사용하지 않는 같은 H.264 1080p60 영상으로 다시 측정했다. 각 칸은 300프레임 중 누락 수다. 조작창은 재생 위치에 맞춰 갱신하는 HTML 컨트롤이다.

| 브라우저 경로 | 영상 디코더 | 조작창 숨김 | 조작창 표시 |
| --- | --- | ---: | ---: |
| Qt WebEngine 6.8.2 기본 | FFmpeg 소프트웨어 | 118 | 148 |
| Qt WebEngine, 가속 디코딩 허용 | FFmpeg 소프트웨어 | 116 | 146 |
| Pi OS Chromium 156 독립 실행 | V4L2 하드웨어 | 182 | 172 |
| Chromium, Wayland 오버레이 허용 | V4L2 하드웨어 | 196 | 196 |
| Qt WebEngine, 기존 VoltaOS 렌더링 일시 중지 | FFmpeg 소프트웨어 | 87 | 133 |
| Chromium, 기존 VoltaOS 렌더링 일시 중지 | V4L2 하드웨어 | 168 | 118 |

- Qt의 진단 보고에서 FFmpeg를, Chromium에서 V4L2를 확인했다. 측정 중 KMS에 제출된 화면은 RGB였으며 영상 전용 YUV 플레인은 관찰되지 않았다. 이 결과만으로는 Chromium에서 영상 버퍼를 RGB로 합성한 시점과 Cage에서 플레인 배치를 결정한 시점 중 어느 쪽에서 직접 출력 경로가 끊기는지 확정할 수 없다. [Qt WebEngine 합성 구조](https://doc.qt.io/qt-6.8/qtwebengine-features.html#hardware-acceleration) · [Pi 4 Chromium 표시 경로 보고](https://github.com/raspberrypi/trixie-feedback/issues/109)
- 기존 VoltaOS의 `QSGRenderThread`는 측정 전 CPU 코어 하나에 가까운 부하를 냈다. 일시 중지 시험 뒤 정상 복귀했다. 격리 환경에서 Qt 기본 렌더 루프와 ANGLE GLES를 비교하고 임시 Mesa V3DV 드라이버를 추가해 봤으나 큰 개선이 없었다. Qt와 ANGLE을 모두 Vulkan으로 바꾼 시험은 필요한 기능을 지원하지 않아 시작에 실패했다. 운영 패키지나 렌더링 설정에 적용한 변경은 없다.
- 디코딩한 영상 버퍼를 EGL에서 직접 가져오는 Chromium 옵션도 진단 프로필에서 시도했다. 비교 기준과 옵션 적용 양쪽에서 DevTools의 페이지 응답이 시간 내 반환되지 않아 이 시험의 성능 결과는 보류했다. [Chromium의 영상 버퍼 가져오기 옵션](https://chromium.googlesource.com/chromium/src/+/fb42a91ffae45f6a7c1639ebf0f1622b7c346d1d)
- 브라우저 내부에서 디코딩한 버퍼가 Chromium 또는 Qt에서 Wayland로 제출되는 단계와 Cage의 출력 플레인 배치를 같은 재생 구간에 맞춰 계측한다. 기존 VoltaOS의 프레임 갱신을 유발하는 QML 항목도 별도 계측한다. 조작창 표시와 분할 모드에서 프레임 손실이 거의 없는지도 실제 1920×720 HDMI와 YouTube에서 확인한다.

#### Pi 4 영상 플레인 패치 검증

- [Pi 4 재현 보고](https://github.com/raspberrypi/trixie-feedback/issues/109)의 Chromium 패치 2개를 Chromium 156.0.8078.114 태그의 해당 파일 3개에 적용했다. Pi OS 패키지의 Debian 패치에서 이 파일들을 변경하는 항목은 찾지 못했다. ARM64 시험 빌드에는 Pi OS의 V4L2 관련 패치도 포함해야 한다.
- wlroots 패치 3개는 실제 Pi OS 버전 `0.20.2-1+rpt5`의 소스 패키지를 풀어 적용했다. `LIMITED_RANGE`가 `FULL_RANGE`보다 먼저 선언되는 변경은 이미 반영돼 있어 세 번째 패치에서 대조 후 해당 부분만 제외했다. 시험 소스의 패치 적용 오류 및 거절 파일을 확인했다. 적용본은 `.volta-pi/video-web-probe/overlay-patches`에 보관했다.
- Pi의 초기 패치 확인 소스는 `~/.cache/volta-overlay.b6wgPo`에 있다. 실제 빌드는 `D:\AutoCore-Build`의 전용 Debian 13 WSL(`AutoCoreBuild`)에서 ARM64로 교차 컴파일한다. 체크섬을 확인한 Pi OS 원본 소스에 기존 배포 패치와 시험 패치를 차례로 적용했고, 두 시험 패키지 버전에 `+autocore1`을 붙였다. 실행본 전달과 HDMI 검증은 빌드 완료 뒤 진행한다. [Chromium Linux 빌드 요구사항](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/build_instructions.md#system-requirements)
- 전송할 크기의 기준은 Pi OS 기존 `chromium`, `chromium-common`, `libwlroots-0.20` 패키지 합계 약 169MB, 설치 크기 약 379MiB다. 실제 시험 패키지 크기와 ARM64 의존성은 결과물로 확인한다. 소스와 중간 빌드 파일은 D:에 둔다.
- `libwlroots-0.20_0.20.2-1+rpt5+autocore1_arm64.deb`를 교차 빌드했다. 패키지는 397,320바이트, 설치 크기는 1,439KiB다. Pi의 시험 폴더에서 Cage 0.3.1이 수정 라이브러리를 로드하고 별도 headless 세션에서 Wayland 클라이언트와 통신하는 것을 확인했다. 실제 HDMI와 Chromium의 영상 플레인 검증은 별도로 진행한다.
- D:의 `AutoCoreBuild` WSL에서 `/srv/autocore-build/chromium-build.log`에 Chromium 빌드를 기록한다. GN 부트스트랩에는 x86-64 호스트용 플래그를 사용하고, Chromium 본체의 컴파일 명령에 `--target=aarch64-linux-gnu`가 들어가는 것을 확인했다. 완료되면 `chromium`과 `chromium-common`의 ARM64 결과물만 설치 전 시험 폴더에 풀고, 기존 Cage 출력과 수정 wlroots의 실제 HDMI 프레임 누락을 비교한다.

- 상주 libmpv에 로컬 WAV를 전달한 뒤 재생 시계가 움직이기까지 158~275ms였다. 공개 곡 두 개의 주소 조회만 실행하면 환경 부하가 있는 조건에서 7.334초와 25.557초가 걸렸다. 미리 조회를 하지 않은 곡을 같은 Pi에서 눌렀을 때 첫 소리까지의 시간으로 스트리밍 경로 대안을 비교한다.

### YouTube Music 곡 전환 지연

- 실행 중인 서비스와 같은 소스로 Pi에 격리된 무음 시험을 했다. 공개 곡 3개의 선택 요청은 0.005~0.038초 만에 처리됐다. 처음 재생에 13.682~14.910초가 걸렸으며, 그중 `yt-dlp` 주소 조회는 12.421~13.696초, 주소 확인용 HTTP 요청은 0.341~0.457초였다. 주소가 준비된 후 오디오 재생 시계가 움직이기까지는 약 0.77~0.88초였다.
- 마지막 곡을 다시 선택하자 이미 확보한 주소를 사용해 0.632초 만에 재생됐다. Qt 화면과 순정 AUX가 아닌 Python 서비스와 libmpv의 무음 출력을 기준으로 측정했다.
- `yt-dlp --version`으로 외부 요청 없는 프로그램 시작은 1.645~1.764초였다. 한 곡의 주소 조회 13.932초를 추적한 시험에선 YouTube 페이지와 플레이어 API에 여러 번 요청했고, Node의 JavaScript 처리에 5.784초가 걸렸다. CPU 시간 합계는 7.943초였다. 저전압이나 스로틀링은 확인되지 않았다.
- 공개 곡 두 개를 매번 빈 캐시에서 같은 음원 형식으로 조회했다. 서버의 HLS·DASH 형식 목록 조회를 생략하면 12.66→11.67초, 12.86→11.69초였다. 두 설정 모두 형식 140을 골랐고 16KiB 음원 요청은 HTTP 206으로 성공했다. 이 옵션은 약 1초를 절약했고 JavaScript 처리 지연은 남았다. [yt-dlp 추출 옵션](https://github.com/yt-dlp/yt-dlp#youtube) · [StemDeck 실행 환경 비교 사례](https://github.com/stemdeckapp/stemdeck/issues/438)
- 곡 목록은 상단 최대 6개와 재생 중 다음 곡의 주소를 미리 요청한다. 아직 주소가 없는 곡은 같은 조회를 기다린다. 운영 재생 경로에 적용한 변경은 없다. 진단 도구는 `.volta-pi/ytmusic-latency-probe.py`에 있다.

#### 사전 조회 없이 20곡 비교

Pi 4에서 같은 공개 곡 20개를 각 후보에서 처음 요청했다. 기존 서비스 소스의 주소 확인과 libmpv 무음 출력을 사용했다. 로그인 세션 없이 시험했다. CPU는 곡당 프로세스 트리의 CPU 시간, RAM은 약 150ms 간격으로 샘플링한 프로세스 트리 RSS 합계의 곡별 최고값이다. 표는 중앙값이다.

| 경로 | 첫 재생 | 주소 확인 완료 | JS 실행 | CPU | 최고 RSS | 재생 시작 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| yt-dlp + Node 22.23.5 | 13.98초 | 13.28초 | 6.09초 | 13.97초 | 556.7MiB | 20/20 |
| yt-dlp + Deno 2.9.6 | 14.43초 | 13.75초 | 6.41초 | 14.33초 | 608.9MiB | 20/20 |
| ytm-rs 방식의 비로그인 직접 요청 시험 | 성공한 곡 1.38초 | 성공한 곡 0.63초 | 0초 | 0.03초 | 162.9MiB | 1/20 |
| YouTube.js 18.3.0 기본 경로 | — | 주소 반환 실패 | — | 0.12초 | 129.9MiB | 0/20 |

- 성공률은 무음 재생 시계가 진행된 곡을 기준으로 했다. 직접 요청 방식의 CPU·RSS는 실패까지 포함한 전체 곡의 중앙값이다. 직접 요청에 실패한 곡 세 개를 다시 확인하니 `LOGIN_REQUIRED`였고 HLS 목록과 재생 형식이 없었다. YouTube.js는 기본 경로에서 20개 모두 `No valid URL to decipher`였고, 웹 클라이언트 선택 시험 2곡도 같은 결과였다. 로그인·Premium과 장시간 출력은 시험하지 않았다.
- YouTube.js 실패 중 2곡은 재생 상태 `OK`이고 오디오 형식 4개와 SABR 주소가 있었지만, 형식별 직접 주소와 서명 필드가 없었다. 따라서 이 응답을 처리하려면 mpv에 URL을 넘기는 기존 방식 앞에 SABR 오디오 수신·변환 계층을 추가해야 한다. 직접 요청 방식은 비로그인 성공률을 근거로 운영 경로에 적용하지 않았다.
- YouTube.js 자원 값은 같은 20곡을 별도로 실행해 주소 조회 실패까지 사용한 Node 프로세스만 측정한 값이다. 재생까지 진행한 다른 후보의 프로세스 트리 값과 동일 조건으로 비교할 수 없다.
- ytm-rs 방식대로 YouTube Music 페이지에서 받은 공개 방문자 정보로 세션을 초기화하고 같은 20곡을 다시 시험했으나 재생 성공률은 1/20이었다. 성공한 곡은 1.23초였다. 비로그인 직접 요청 시험은 ytm-rs의 전체 엔진과 로그인 재생을 검증한 결과가 아니다.
- YouTube.js는 Player 버전별 처리 결과를 저장한다. InnerTubeX는 Kotlin QuackJS의 컴파일 결과를 한 프로세스에서 재사용한다. Metrolist는 InnerTubeX 계열의 해석 결과를 자체 재생 계층에 전달하며, SABR 형식은 별도 처리한다. ytm-rs는 일반 재생 경로에 직접 요청을 사용하고 다른 재생 경로에서는 내장 QuickJS 바이트코드를 재사용한다. [YouTube.js Player](https://github.com/LuanRT/YouTube.js/blob/main/src/core/Player.ts) · [InnerTubeX 구현 설명](https://github.com/MetrolistGroup/innertubex/blob/main/README.md) · [Metrolist 재생 경로](https://github.com/MetrolistGroup/Metrolist/blob/main/docs/audio-cache.md) · [ytm-rs JS 처리](https://github.com/grapedjuice/ytm-rs/blob/main/src/jsc.rs)

#### 곡마다 반복하는 JavaScript 처리 개선

- 설치된 yt-dlp 2026.11.23의 EJS는 같은 버전의 YouTube 플레이어 JavaScript를 재사용하는 기능을 제공하며 기본값은 비활성화 상태다. 이 기능만 켜고 기존 경로와 같은 공개 곡 6개를 비교했다. 처음 재생 중앙값은 13.79초에서 7.79초로 줄었고 6곡 모두 재생됐다. 이미 처리한 플레이어 버전을 사용하는 4곡의 JavaScript 실행은 0.95~1.04초였다. 새로운 플레이어 버전이 처음 등장한 2곡의 첫 재생은 12.46~12.65초였다. [yt-dlp EJS 구현](https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/youtube/jsc/_builtin/ejs.py)
- 재사용 대상은 여러 곡에서 공통으로 사용하는 플레이어 코드의 전처리 결과다. 이 실험에서 각 곡은 선택 후에 음원 주소를 새로 조회했다. HLS·DASH 및 초기 응답 조회까지 생략한 변형은 일부 곡에서 첫 주소가 거절되어 백업 조회를 시작했고 지연이 커졌다.

#### InnerTubeX JVM 재생 경로

- Pi ARM64에서 InnerTubeX 커밋 `a9f8bef9c3a398e4e9821d7eeccaef0391cd7c9c`의 공식 JVM 시험 프로그램을 빌드했다. 익명 세션에서 각 곡을 처음 요청해 AAC 140으로 디코딩하자 3곡 모두 재생됐으며 첫 오디오 구간까지 각각 6.285초, 2.782초, 2.279초였다. 같은 곡을 이어서 다시 조회하는 시험은 0.396~0.483초였다. 이 값은 공식 도구의 PCM 디코딩 계측이며 VoltaOS libmpv를 통과하는 시간은 별도로 계측한다. [InnerTubeX 추출 문서](https://github.com/MetrolistGroup/innertubex/blob/main/README.md)
- 기존 20개 영상 ID를 공유 InnerTubeX 엔진과 VoltaOS 음원 중계 및 libmpv 무음 출력으로 재시험했다. 곡별 URL을 사전 준비하지 않았다. 20/20곡에서 재생이 시작됐고, 선택 후 첫 재생 중앙값은 1.214초, 90백분위수는 1.391초, 2초 이내는 18/20곡이었다. 공용 엔진의 초기화까지 포함한 첫 요청은 11.867초였다. CPU 시간 중앙값은 1.406초, 프로세스 트리 최고 RSS의 중앙값은 392.35 MiB였다. [Pi 계측 원본](.volta-pi/ytmusic-engine-results/innertubex-volta.jsonl)
- EJS 전처리만 재사용한 20곡 시험은 20/20곡이 시작됐고 중앙값은 11.258초였다. 이 실행의 앞부분은 InnerTubeX 시험과 일부 겹쳐 yt-dlp의 단독 성능과 직접 비교하기 어렵다. [EJS 20곡 계측 원본](.volta-pi/ytmusic-engine-results/preprocessed-twenty.jsonl)
- 배포 후보는 서비스 시작 시 공용 플레이어와 암호 처리기를 초기화한다. 곡별 URL 조회는 곡을 선택할 때 시작한다. 준비에 17.053초가 걸린 실행에서 새 곡 20/20곡이 모두 InnerTubeX로 재생됐다. 첫 재생 중앙값 1.078초, 90백분위수 1.339초, 2초 이내 19/20곡이었다. 가장 오래 걸린 곡은 공용 초기화 뒤 첫 곡으로 2.282초였다. 곡당 CPU 시간 중앙값은 13.970초에서 1.337초, 프로세스 트리의 곡별 최고 RSS 중앙값은 556.7 MiB에서 426.7 MiB로 줄었다. 기존 엔진만 사용하도록 강제한 곡은 11.307초에 재생됐다. [배포 후보 계측 원본](.volta-pi/ytmusic-engine-results/innertubex-integrated.jsonl)
- Pi의 `~/.local/lib/volta-innertubex/run`에 Java 모듈과 빌드 결과를 설치했다. `services/innertubex_resolver.py`가 로컬 파이프로 곡 ID를 전달하고 기존 HTTP 확인과 mpv 재생을 사용한다. 준비 중이거나 음원 조회·검증이 실패하면 기존 yt-dlp 경로가 동작한다. InnerTubeX가 설치된 환경에서는 목록에서 곡별 주소를 미리 조회하는 `/prefetch` 요청을 생략한다. 음악 서비스만 재시작해 새 워커와 로컬 상태 API가 떠 있는지 확인했다. 공개 곡으로 계측했으며 사용자 계정의 전용 콘텐츠, 실제 AUX 출력, 재부팅 직후의 첫 요청은 별도다.
- 사용자가 첫 곡 20초 이상 지연을 보고했다. 음악 서비스 시작과 동시에 공개 곡을 선택하자 기존 배포본은 31.063초 뒤 재생됐다. InnerTubeX가 준비 중이면 기존 yt-dlp로 전환하는 경로에서 주소 조회만 29.553초였다. 기존 지원 경로와 InnerTubeX의 늦은 응답을 둘 다 허용한 첫 시험도 24.211초가 걸렸다. 이 값들은 공용 엔진이 준비된 뒤 계측한 20곡 표와 시작 조건이 다르다.
- 새 버전은 초기화 요청에 즉시 응답해 첫 곡 요청을 받고, 처음 한 곡의 직접 조회에 CPU를 먼저 사용할 시간을 준다. 백업을 시작한 뒤에도 두 엔진 중 먼저 검증된 음원을 사용한다. Pi에서 같은 공개 곡을 서비스 시작과 동시에 요청한 시험은 31.063초에서 17.050초로, 서비스 시작 10초 후 요청한 별도 시험은 22.785초에서 6.400초로 줄었다. 다음 두 곡은 최종 재검증에서 3.186초와 3.061초였다. 시험은 격리된 libmpv 무음 출력으로 측정했다. 승인 후 음악 서비스만 재시작했고 새 엔진 프로세스와 서비스 응답을 확인했다.

## 기준 빌드 재현

Raspberry Pi OS Lite 64비트 Debian 13의 VoltaOS 소스 폴더에서 실행한다.

```sh
sh scripts/pi4-dependencies.sh
cmake -S . -B build/Release -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/Release --parallel 2
file build/Release/VoltaOS
```

마지막 명령에서 `ARM aarch64`를 확인한다. 기존 데스크톱 세션 없이 첫 프레임까지 실행되는지 점검하는 명령은 다음과 같다. 출력 모드·터치·그래픽 성능은 패널을 연결한 KMS 세션에서 측정한다.

```sh
QT_QPA_PLATFORM=wayland QT_WAYLAND_CLIENT_BUFFER_INTEGRATION=wayland-egl \
VOLTA_OPENGL_ES=1 VOLTA_DIR="$PWD" WLR_BACKENDS=headless WLR_RENDERER=gles2 \
WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128 \
    timeout 60s dbus-run-session -- cage -- ./build/Release/VoltaOS
```

Cage, XWayland, 로그인 세션의 `XDG_RUNTIME_DIR`과 V3D 렌더 노드 접근이 필요하다. 지도 플러그인의 ARM64 산출물과 지도 서비스 키도 별도 필요하다. MapLibre 빌드 기준은 원본이 명시한 [커밋 7da5c15](https://github.com/maplibre/maplibre-native-qt/tree/7da5c15c8ffef4f4593afebebfee548218e53ab1)이다.

## 첫 Pi 접속 기록

- PC의 QEMU 환경에서 Debian 13.8 ARM64·Qt 6.8.2로 원본 CMake 실패를 재현했다. 공개 소스에 없는 Android Auto 키 파일 읽기가 원인이었다. 수정 이후 Qt Location이 참조하는 private 헤더와 XKB 개발 패키지를 추가해 CMake 구성·생성을 통과했다. 컴파일러 검증 산출물은 AArch64 ELF였으며 전체 Release 컴파일과 HDMI 실행은 별도 검증 항목이다.
- Pi 4 Model B Rev 1.2, Raspberry Pi OS Lite의 Debian 13 기반 ARM64 환경을 SSH로 확인했다.
- 최적화 전 첫 관측에서 `systemd-analyze time`은 커널 5.226초, 사용자 공간 126.071초, 합계 131.298초를 보고했다. 부팅에 걸린 서비스 중 네트워크 대기와 cloud-init 시간이 길었다. 이미지 설치 직후 부팅 지연과 상시 부팅 지연을 분리하려면 재부팅 후 다시 계측해야 한다.
- 같은 시점에 `get_throttled` 값은 `0x50005`였다. 현재 저전압 및 스로틀링이 포함되어 있으므로 이 조건으로 성능 목표를 판정할 수 없다. [Raspberry Pi 상태 비트 설명](https://www.raspberrypi.com/documentation/computers/os.html#get_throttled)
- 케이블을 교체하고 재부팅한 뒤 `get_throttled=0x0`을 확인했다. 해당 부팅에서 커널 + 사용자 공간 합계는 82.003초, `multi-user.target`은 사용자 공간 시작 후 18.295초였다. 둘 다 VoltaOS 첫 프레임 시간과 다른 지표다. 소스 압축본의 SHA-256을 대조한 뒤 Pi에서 네이티브 빌드를 시작했다.
- Pi의 Qt 의존성 설치와 CMake 구성·생성이 통과했다. Wi-Fi로 다시 접속했을 때 네이티브 컴파일이 계속 진행 중이었다. Cage의 헤드리스 백엔드에서 Pi의 `/dev/dri/renderD128`, Broadcom V3D 4.2, OpenGL ES 3.1을 실제로 초기화했다. 이 확인은 Cage 자체에 해당하며 VoltaOS의 첫 프레임 및 CPU·GPU 사용량 계측은 별도다.
- Pi에서 VoltaOS Release가 AArch64 ELF로 링크됐다. 초기 화면 실행 중 Qt WebEngine 6.8의 `QQuickWebEngineViewPrivate::getUserScripts()`에서 SIGSEGV를 재현했다. 브라우저와 웹 앱의 스크립트 컬렉션을 두 뷰가 공유하는 WebEngine 프로필에 배치하는 수정본을 다시 빌드했다. [Qt 6.8 WebEngineProfile API](https://doc.qt.io/qt-6.8/qquickwebengineprofile.html)
- 수정본의 시작 화면을 Pi에서 실제로 캡처했다. `VOLTA_OPENGL_ES=1`로 V3D의 OpenGL ES 3.1을 초기화한 실행에서 그래픽 파이프라인 실패가 0건이었다. 시작 화면의 첫 프레임은 애플리케이션 시작 후 16.328초였으며, V3D 셰이더를 처음 준비한 관측치다. 테스트용 Cage 백엔드의 화면 크기는 1274×687이었다.
- 별도 테스트 데이터에서 시작 마법사를 건너뛰어 홈 화면을 캡처했다. 홈의 차종·계기 값은 원본 UI 기본값이며 실차 신호가 아니다. 차량 모델은 선택되지 않았고 MapLibre 지도 플러그인은 제공자 미지원으로 남아 있다.

### Pi 홈 화면의 초기 계측

동일 Pi에서 Cage 헤드리스, 1274×687, GLES, 캡처 비활성 조건으로 두 모드를 한 번씩 측정했다. 프로세스 시작부터 첫 프레임까지의 시간과, 첫 프레임 후 약 10초가 지난 시점부터 5초간의 프로세스 카운터를 기록했다.

| 측정 항목 | 기본 | 기존 저전력 모드 |
| --- | ---: | ---: |
| 첫 프레임 | 12.400초 | 9.365초 |
| 앱 메모리 PSS | 412.2 MiB | 406.6 MiB |
| 앱 CPU, 5초 창에서 코어 하나 기준 | 0.0% | 0.0% |
| 앱 V3D 렌더 엔진, 5초 카운터 차이 | 99.7% | 99.7% |

이 샘플은 화면이 고정된 구간의 앱 CPU와 V3D 엔진 시간이다. 시스템 전체 사용량, 실제 HDMI 화면 지연, 반복 시동 성능 또는 저전력 설정의 효과를 검증하는 자료로 쓰려면 동일 조건의 반복 측정이 필요하다. 저전력 모드는 테스트 설정에만 적용했다.

당시 HDMI-A-2의 활성 모드는 1920×1080 @ 60 Hz였다. 배송 대기 중에는 가상 출력으로 검증을 이어갔다. HDMI 1920×720 모드와 USB 터치 검증은 목표 패널이 필요하다.

## 패널 배송 전 진행 기록

- Raspberry Pi OS Lite에서 Weston의 가상 1920×720 출력과 Broadcom V3D 렌더러로 홈, 설정, 로컬 음악 화면을 캡처했다. 8:3에서 컨트롤 크기를 세로 높이로 정하고 기본 화면 분할을 640+1280px로 설정했다. 도크 높이는 72px이다.
- 별도의 가상 X11 화면에서 분할 바를 200px 드래그했다. 차량 쪽 패널이 640px에서 840px로 늘었고, 비율 43.75%가 독립된 테스트 설정에 저장됐다. 양쪽 끝을 넘겨 드래그하면 25%와 55%로 제한되는 것도 확인했다.
- 차량 3D 모델을 선택하기 전에는 기존의 빈 3D 렌더를 2D 배경으로 대체했다. 가상 1920×720 홈에서 앱 첫 프레임은 레이아웃만 적용한 실행의 13.669초에서 수정본 6.187초로 줄었다. 두 수치는 각 한 번의 앱 실행 로그이며, 실차 시동 시간의 반복 측정은 남아 있다.
- MapLibre도 빌드 중이던 별도 1920×720 가상 홈 실행에서는 첫 프레임이 10.489초였다. 첫 프레임 후 약 10초를 두고 5.1초 동안 계측한 앱 프로세스는 CPU 한 코어 기준 83.6%, PSS 411.4 MiB, V3D 렌더 엔진 시간 37.0%를 기록했다. 실제 HDMI와 동일 부하 조건에서 반복 계측이 필요하다. 가상 세션에서 PipeWire의 전화 서비스 이름을 찾지 못해 HFP가 재시도했다. 음악과 분리해 실제 통화 세션에서 확인한다.
- NumPy가 누락돼 반복 종료되던 지도 프록시가 Pi의 `127.0.0.1:9098/ping`에 응답했다. MapLibre Native Qt는 고정 원본 커밋을 사용한다. Debian 패키지와 같은 6.8.2 Qt private 헤더와 ICU 개발 패키지를 사용해 Pi에서 ARM64 OpenGL Release를 빌드했다. Qt Location의 MapLibre 매핑 관리자 초기화를 확인한 뒤 런타임을 `~/.local/share/volta_os/maplibre`에 설치했다. 2026-12-04에 확인한 VoltaOS 가상 실행 로그에는 이 경로와 첫 프레임이 기록됐다. 실제 지도 타일과 오프라인 경로 탐색은 별도 시험이다. [MapLibre 공식 빌드 안내](https://maplibre.org/maplibre-native-qt/docs/md_docs_2Building.html)
- 테스트용 WAV를 로컬 음악 서비스가 인덱싱하고 재생했다. MPRIS를 인식했고, PipeWire 가상 스피커에서 재생 진행 시간이 증가했다. 이어서 Pi의 3.5mm 장치에서 무음 PCM 재생이 성공했으며, WirePlumber 기본 출력을 해당 아날로그 장치로 설정했다. 차량 스피커에서의 AUX 테스트는 실차가 필요하다.
- `scripts/pi4-kiosk.sh`와 `packaging/volta-kiosk@.service`를 Pi에 배치했고 `systemd-analyze verify`를 통과했다. 키오스크 실행 파일을 Cage 가상 백엔드에서 실행해 첫 프레임 7.514초를 확인했다. `scripts/pi4-stage-boot.sh`로 무지개 화면과 콘솔 출력을 숨기는 설정 후보를 별도 폴더에 만들었다. 후보 파일이 원래 루트 파티션과 직렬 콘솔을 유지하는지 확인했다. 실제 부팅에 적용하고 화면 전환을 보는 시험은 목표 패널 도착 후 진행한다.
- 2026-12-04에 `volta-kiosk@piuser.service`를 Pi의 `multi-user.target` 시작 대상으로 등록했다. `systemctl is-enabled`로 VoltaOS와 SSH가 모두 활성화돼 있음을 확인했다. 현재 콘솔 세션을 유지한 채 다음 부팅부터 시작되도록 등록했다. 재부팅 후 HDMI에 앱 첫 프레임이 실제 표시되는지는 확인 전이다.

같은 가상 출력으로 수정본을 재현하려면 Pi에서 Weston을 설치하고 아래 명령을 실행한다.

```sh
sh scripts/pi4-virtual-preview.sh "$HOME/.cache/volta-preview" settings
```

두 번째 인자를 생략하면 홈, `localmusic`을 넘기면 로컬 음악을 띄운다. 스크립트가 각 실행의 PNG와 로그를 별도 폴더에 기록한다. 목표 패널을 연결하면 EDID에 1920×720 모드가 있는지 확인한다.

## DiPlay 재사용 범위

[DiPlay 공개 소스](https://github.com/shihabal3amri/DiPlay)와 [Android 4.2 대응 파생판](https://github.com/JoeFee2024/DiPlay-Legacy-Android4.2)은 공개 코드와 배포 APK의 런타임 정체성 자산을 구분한다. 사용자가 성공한 LS800T 환경은 Android 4.4.3이므로, Android 7 이상을 요구하는 일반 공개판과 동일한 빌드로 간주할 수 없다. [DiPlay 설치 문서](https://github.com/shihabal3amri/DiPlay/blob/main/docs/INSTALL.md)

다운로드 폴더의 `DiPlay-LS800T-diag2.apk`는 패키지 `com.shihab.diplay.ls800tdiag`, 버전 `0.2.78-ls800t-diag2`(코드 100), 최소 SDK 19를 선언한다. REA 아카이브 근거 `ev_8b4d12089b20eea163974225ac4cc723a4ba638ae5f38fa14078d6accf4ec68a` 및 Android `aapt`의 매니페스트 출력으로 확인했다. Windows Application Control이 REA의 JADX 네이티브 모듈 로드를 차단해 APK 내부 메서드 디컴파일은 검증 범위에서 빠졌다.

APK에 ARM64 라이브러리는 있다. 마이크와 핫스팟 모듈의 ELF가 Android용 `libc.so`, `libm.so`, `libdl.so`를 참조하는 것을 확인했으므로, Pi의 glibc 환경에서는 해당 바이너리를 그대로 쓸 수 없다. 정확히 같은 진단 빌드의 공개 소스와 실제 LS800T 설치본 일치 여부는 아직 확인되지 않았다. [REA 보관 증거](.volta-pi/diplay-rea-evidence.json)

| 계층 | Pi 검증 대상 |
| --- | --- |
| 세션 및 인증 | Android 의존성이 낮은 코드부터 검토한다. 공개 소스의 재사용 가능성과 별도로 Pi에서 사용 가능한 적법한 헤드유닛 인증 경로를 확인해야 한다. [Apple MFi](https://mfi.apple.com/en/how-it-works) |
| 무선 연결 | Pi의 무선 드라이버는 AP와 클라이언트 동시 운용을 같은 채널에서만 허용한다고 보고했다. Bluetooth 서비스는 실행되지만 어댑터는 꺼진 상태였다. BlueZ·NetworkManager로 페어링, 절전 복귀, 재접속과 여러 폰의 재선택을 분리해 재현한다. 접속 중인 Wi-Fi를 바꾸는 시험에서는 관리용 연결을 먼저 확보한다. |
| 영상 | DiPlay의 [AndroidMediaSink](https://github.com/shihabal3amri/DiPlay/blob/476e3115daad4727d9c1049a735e3f822841b535/shared/src/main/java/com/shilapi/xcertplay/media/AndroidMediaSink.kt)는 `MediaCodec`과 `Surface`를 사용한다. Linux FFmpeg/Qt Multimedia를 검증하고 VoltaOS의 QML 뷰와 터치 좌표를 재사용한다. |
| 음향 및 마이크 | DiPlay는 재생에 `AudioTrack`, [마이크](https://github.com/shihabal3amri/DiPlay/blob/476e3115daad4727d9c1049a735e3f822841b535/shared/src/main/java/com/shilapi/xcertplay/media/MicrophoneUplink.kt)에 `AudioRecord`와 Android 오디오 효과를 사용한다. PipeWire/ALSA 및 Qt Audio에서 AUX 재생·안내 믹싱·통화·Siri를 실제 iPhone으로 각각 확인한다. |

이 순서에서 테스트 영상·음원·터치가 동작해도 실제 iPhone의 무선 세션, 인증 및 재접속 시험을 통과하기 전까지 CarPlay 완료로 기록하지 않는다.

## 차량 데이터 및 Rust 적용

- 차량에서 확인된 경로는 트립 USB-A와 순정 AUX다. 기존 APK에서 USB 시리얼 115200 8N1과 `0xA3` 볼륨 후보를 확인했다. `0xA5` 계열의 톤 데이터와 `0xA7` 버튼 해석은 원본 화면과 실차 캡처로 교차 확인한다. 실제 초기 요청·응답 필요 여부와 RPM·냉각수 데이터 가용성은 미확정이다. [배선 기록](차량-배선-기록.md)
- CAN은 컨트롤러 listen-only와 가능한 경우 트랜시버 송신 차단을 함께 검증한다. 벤치에서 데이터·ACK·오류 프레임 송신이 없음을 확인하고, 기존 차량 버스에 추가 종단저항을 연결하지 않는다. 미확인 신호를 계기 값으로 확정하지 않는다.
- 현재 [Rust Anything](https://github.com/erkamyaman/rust-anything)은 설치를 보류한다. ARM64에서 우선 해결할 문제는 Qt/지도 바이너리 호환성과 그래픽·서비스 조건이다. 나중에 실측 병목이 확인되면 USB/CAN 파서나 장시간 수집 서비스를 작은 단위로 비교한다. 같은 원본 캡처로 파싱 결과·오류 처리·재연결을 대조하고 CPU, PSS, p50/p95 처리 지연과 손실률을 평가한다.

## 1080p 실물 사용 후속 작업

- 실제 모니터에서 초기 설정이 표시됐고 순정 AUX를 통해 오디오가 나온 것을 사용자가 확인했다.
- 한국어 UI는 언어 선택에 `한국어`를 추가하고 초기 설정, 홈, 설정, 미디어와 오류 메시지까지 번역한다. 화면 키보드는 두벌식과 한/영 전환, 초성·중성·종성 조합 및 조합 중 삭제를 구현한다. 일반 입력창과 웹 입력창 양쪽에서 확인한다. Korean CJK 글꼴이 없던 Pi 사용자 계정에는 Noto CJK를 설치했다. 브라우저의 글자 선명도는 수정본에서 다시 확인한다.
- 초기 설정의 인증 정보는 선택 기능으로 분리한다. Mapbox는 경로·교통, MapTiler는 지도 배경, TomTom은 주소·장소 검색, OpenWeatherMap은 강수 레이더 보조, Spotify ID와 Secret은 연동용이다. 건너뛴 상태의 메뉴를 검증하고 해당 기능을 켤 때 등록할 수 있게 흐름을 정리한다.
- 초기 시스템 점검에 Spotify Python 라이브러리와 Bluetooth 연락처·문자 연동을 선택 항목으로 표시한다. Pi에 `spotipy` 2.26.0과 `spotifyscraper` 3.9.2를 설치하고 `/usr/bin/python3`에서 불러오는 것을 확인했다. `bluez-obexd` 5.82를 설치해 기본 Bluetooth 서비스와 수정된 VoltaOS의 실행을 확인했다. Spotify Connect는 선택 항목이고 공식 설치 안내를 표시한다. 실제 휴대폰 연락처 동기화와 Spotify 계정 재생은 별도 검증이다.
- 실물 터치에서 기본 화면과 설정 목록의 손가락 스크롤, 버튼 위에서 시작하는 스와이프, 브라우저의 페이지 스크롤과 링크 오작동 여부를 확인한다. 마우스 드래그도 같은 페이지에서 따로 확인한다.
- 브라우저의 로딩 시간과 입력 응답을 분리해 측정한다. 1080p의 앱과 WebEngine이 CPU를 함께 쓰고 CJK 글꼴이 없었으며, WebEngine 설정은 가속 영상 디코딩을 끈다. 홈과 브라우저 개방 상태를 비교하고 글꼴, 페이지 로딩과 V3D 합성 병목을 각각 검증한다.
- Bluetooth 어댑터는 감지됐으나 `rfkill`에서 소프트 차단 상태였고 BlueZ 전원 켜기가 실패했다. 관리자 권한으로 차단을 해제하자 VoltaOS API가 검색 시작에 성공하고 `discovering: true`를 보고했다. 짧은 검색에는 장치가 없었고 실제 페어링은 검증 전이다. Pi의 시스템 Python에서 누락된 `ytmusicapi` 1.12.4를 설치하고 import를 확인했다. 앱에서 로그인·재생은 다시 확인한다.
- 날씨는 실제 GPS 수신 좌표를 사용하며 첫 위치 전에는 GPS 대기 상태로 표시하도록 수정했다. 상단 에어백 배지도 숨겼다. ARM64 수정본을 빌드한 뒤 키오스크를 재시작했고 앱 프로세스, Bluetooth 전원 상태와 지도 프록시 응답을 확인했다. 실제 화면의 배지와 한글 렌더링, GPS와 인터넷 연결 시 현재 위치 날씨는 화면과 수신기로 확인해야 한다.
- 후속 1080p 사용에서 한글과 YouTube Music의 글자 표시가 나아졌고, 브라우저 YouTube는 AUX로 소리가 났다. 전용 YouTube Music의 재생이 약 2초 만에 멈춘 사례에서 Pi에 `yt_dlp`가 없음을 확인했다. Pi 사용자 영역에 yt-dlp 2026.11.23, EJS, ARM64 Node 22.23.5를 설치했다. 전용 음악 서비스만 재시작해 모듈과 Node 로드를 확인했으며, 별도 공개 테스트 영상의 오디오 주소를 가져와 mpv의 무음 출력으로 3초 이상 재생했다. 로그인 계정의 곡과 순정 AUX를 통한 전용 앱 재생은 재시험이 필요하다.
- Theater는 `WebEngineView`로 사이트를 열며, YouTube에 모바일 주소와 Chrome 124 태블릿 식별 문자열을 사용한다. 앱 형태의 전용 실행 화면으로 개편할 경우 YouTube와 YouTube Music은 정식 웹 화면을 사용하고, Netflix는 지원 브라우저와 ARM64 DRM 재생을 실제 Pi에서 검증한다. Cage의 V3D 가속은 확인됐고 현재 Qt WebEngine의 영상 하드웨어 디코딩 플래그는 꺼져 있다. 터치 입력 지연과 영상 디코딩 부하를 독립적으로 측정한다.
- 전용 YouTube Music 재시험에서 로컬 HTTP 중계가 업스트림에서 `416 Range Not Satisfiable`을 받아 재생에 실패하는 사례를 Pi의 격리 테스트로 재현했다. 시작 구간과 범위 응답의 실제 길이를 검증하고, mpv의 숫자 EOF 및 오류 코드를 처리하도록 수정했다. 수정본은 격리 테스트에서 전용 서비스 경로로 공개 오디오 8.1초를 연속 재생했다. 실제 서비스에도 배포했고 키오스크 재시작 후 실행을 확인했다. 이전에 끊겼던 곡 하나는 적용된 코드를 사용한 별도 무음 테스트에서 10.43초 동안 재생이 진행됐다.
- EasyEffects 7.2.3과 평탄한 6밴드 `AutoCore Flat` 프리셋을 설치했다. 무음 오디오로 `EasyEffects → Equalizer → 아날로그 AUX` 연결을 확인했고, 업데이트 후 기본 출력은 아날로그로 유지됐다. 설정에 EQ 토글을 추가하고 해제 시 직전 출력으로 복원하도록 빌드했다. 새 키오스크 첫 프레임과 프리셋 로드까지 확인했다.
- Theater는 YouTube 데스크톱 주소와 설치된 Qt WebEngine의 기본 사용자 에이전트를 사용한다. Chromium 156을 비교용으로 설치했다. Pi의 가상 1080p 출력에서 5초짜리 1080p60 영상의 드롭 프레임은 Qt 기본 H.264 122/300, VP9 117/300, Chromium H.264 203/300, VP9 130/300이었다. Qt에서 영상 디코딩 비활성화 플래그를 제거한 별도 모드도 1080p60에서 더 나빠 기본값은 유지했다. 합성 720p30 VP9는 Qt 기본 3/150, Chromium 2/150이었다. 합성 샘플의 브라우저 계측이며 실제 YouTube 네트워크와 터치 입력 지연은 별도다.
- 네이티브 mpv의 1080p60 H.264 무화면 디코딩에서 `v4l2m2m-copy` 사용을 로그로 확인했다. 동일 샘플의 CPU 시간은 소프트웨어 5.86초, 하드웨어 3.03초였다. 장치는 H.264 및 HEVC 하드웨어 경로를 노출하며, 현재 브라우저의 4K 재생에 관한 결과로 확대하지 않는다.
- 사용자가 순정 AUX에서 전용 YouTube Music 재생을 확인했다. 음량 문제에서는 서로 다른 세 명령으로 같은 출력을 동시에 조절하는 코드를 제거하고 마지막 요청을 순차 적용하도록 바꿨다. 하단의 음량 상승·하강 입력 영역을 스피커 음소거·스와이프 영역과 분리했다. EQ 모드에서는 가상 싱크의 모니터를 거치는 실제 출력 장치에서 음량을 읽고 설정한다.
- EasyEffects의 EQ 대역 값은 저장됐으나 `lsp-plugins-lv2`가 누락되어 격리 측정의 출력 크기가 바뀌지 않았다. Pi에 플러그인을 설치하고 새 데몬이 `/usr/lib/lv2/lsp-plugins.lv2/lsp-plugins-lv2.so`를 로드한 것을 확인했다. 1kHz 톤은 격리 출력에서 음량 상승과 함께 RMS 45.8에서 282.4로, 같은 음량에서 1kHz EQ +9dB 적용 후 795.7로 바뀌었다. 슬라이더는 프리셋을 원자적으로 저장하고 GSettings를 통해 활성 대역을 직접 갱신하도록 바꿨다.
- Qt 가상 키보드의 플랫폼 플러그인이 빠져 있었다. `qt6-virtualkeyboard-plugin`을 설치하고 앱 안에서 화면 키보드를 사용하도록 구성했다. 격리 Wayland 세션에서 일반 Qt 입력칸과 Qt WebEngine의 웹 입력칸 모두 키보드가 표시되고 가상 키 `r`이 입력됐다. 새 ARM64 앱 첫 프레임과 시스템 Qt 입력 플러그인 로드를 확인했다. 실제 패널 터치와 한국어 두벌식 연동은 별도 검증 대상이다.
- 한국어가 기존 화면 키보드의 선택 목록에 없어서 `한국어`를 추가하고, `한/영` 버튼에서 Qt의 `ko_KR` 두벌식 입력기를 열도록 수정했다. 기존 언어 선택은 보존하고 이전 설치에 한국어 선택을 한 번 추가한다. 격리 Wayland에서 실제 VoltaOS 키보드 QML로 `한글`을 입력한 뒤 영문으로 돌아가 `r`을 이어 입력했다. `ko_KR`은 화면 키보드 언어이며 전체 메뉴 번역과 별도다.
- 원본 N‑TRIP APK의 외기 온도 `0xA2` 수신 및 화면 표시 경로, 후진 Android 브로드캐스트 수신을 확인했다. 전체 변속 위치와 도어 이벤트의 바이트 배치는 미확정이다. [N‑TRIP 차량 데이터 재분석](NTRIP_VEHICLE_DATA.md)
- Firefox 161.0을 Pi에 비교용으로 설치했다. 가상 출력을 사용한 통제 시험에서 Firefox는 시험 페이지의 유효한 재생 데이터를 남기지 않아 다른 브라우저와 순위를 매길 수 없다. 1080p HDMI의 기존 Cage 세션에서 네이티브 mpv는 Broadcom V3D와 H.264 하드웨어 디코딩을 동시에 사용했다. 실행 중인 VoltaOS 및 빌드와 함께 측정한 5초 클립에서 디코더 드롭은 0이었으나 표시 단계 드롭이 245프레임이었다. 이번 수치는 영상 디코더가 병목의 전부가 아니라는 근거이며, 렌더링·복사·Wayland 표시의 비중은 별도로 비교해야 한다.
- 같은 Pi의 실제 HDMI 1920×1080 60Hz, 5초 H.264 60fps 합성 영상에서 mpv 내부 패스와 드롭을 계측했다. 기존 `v4l2m2m-copy`/OpenGL 경로는 업로드 평균 23.086ms, Lanczos 색차 보간 두 번째 패스 24.856ms, 표시 드롭 241이었다. `v4l2m2m`으로 버퍼를 바로 매핑하고 선형 필터를 사용하자 매핑 0.047ms, 표시 드롭 63이 됐다. `--hwdec=v4l2m2m --vo=dmabuf-wayland`에서 `drm_prime[yuv420p]`를 확인했고 실제 HDMI 반복 시험에서 표시 드롭 1~2, 디코더 드롭 0이었다. 공개 YouTube H.264 1080p 영상의 약 6초 무음 구간도 동일 경로로 재생돼 표시 드롭 1, 디코더 드롭 0을 기록했다. 기본 내장 브라우저나 Theater에는 이 네이티브 영상 경로를 아직 연결하지 않았다. 결과를 브라우저 4K, DRM 서비스 또는 다른 코덱 전체에 적용하지 않는다.
