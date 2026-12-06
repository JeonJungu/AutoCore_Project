# 대한민국 오프라인 내비게이션

Pi에 데이터를 처음 설치할 때 인터넷이 필요하다. 설치가 끝나면 전체 지도와 미니 지도, 한글 목적지 검색, GPS 기반 자동차 경로와 재탐색은 Pi에서 처리한다. 지도는 Geofabrik의 대한민국 Shortbread 벡터 타일과 로컬 글꼴을 사용한다. 기존 화면과 안내 위젯을 사용하며 밝고 어두운 지도 스타일은 VoltaOS 색상에 맞춰 별도로 정의했다.

## Raspberry Pi OS 설치

VoltaOS 소스 폴더에서 아래를 실행한다. 지도·검색·경로 파일과 준비 중간 파일을 저장할 공간이 필요하다. Pi 메모리가 부족하면 준비 중 VoltaOS를 종료하거나 동일 아키텍처의 Linux 환경에서 자료를 준비한다.

```sh
sudo apt-get install docker.io docker-cli python3-pyosmium curl
sudo systemctl enable --now docker
sh scripts/prepare-offline-navigation.sh
```

준비 스크립트는 현재 사용자로 실행하고 Docker 명령을 실행할 수 있는 계정을 사용한다. 결과는 `data/offline-navigation/`에 저장된다. VoltaOS를 다시 빌드하고 재시작하면 `south-korea.mbtiles`가 있는 경우 오프라인 지도를 선택한다. OSRM은 Pi 내부 `127.0.0.1:5000`에서만 요청을 받는다.

GPS 수신 전에는 서울 시청 주변을 표시한다. USB GPS 또는 블루투스 GPS 수신 후 목적지를 검색하거나 지도에서 핀을 찍어 경로를 요청한다. 교통 정보와 위성 영상은 기존 온라인 지도 서비스에 의존한다.

## 상호명과 상가 주소 검색

기본 목적지 인덱스에 더해 소상공인시장진흥공단 상가(상권)정보를 로컬에서 조회할 수 있다. 공식 ZIP 또는 UTF-8 CSV를 받아 VoltaOS 소스 폴더에서 인덱스를 생성한다.

```sh
python3 scripts/build-offline-shops.py /path/to/semas.zip data/offline-navigation/places_semas.sqlite
```

새 인덱스는 생성이 끝난 뒤 적용된다. 분기별 파일을 같은 명령으로 가져오면 기존 상가 데이터가 교체된다. 상가의 위치는 공단이 제공한 좌표를 사용한다. 건물 출입구의 공식 좌표는 행정안전부 내비게이션용 DB에서 제공하며 별도 신청, 본인 확인 및 이용목적 심사가 필요하다.

- [대한민국 OSM 데이터와 벡터 타일](https://download.geofabrik.de/asia/south-korea/)
- [소상공인시장진흥공단 전국 상가(상권)정보](https://www.data.go.kr/data/15083033/fileData.do)
- [행정안전부 내비게이션용 DB 제공 절차](https://www.data.go.kr/data/15050419/fileData.do)
- [한글 글꼴 파일과 OFL 라이선스](https://www.npmjs.com/package/@inframaps/glyphs-extra)
- [OSRM 경로 API](https://project-osrm.org/docs/v26.9.0/http.html)
