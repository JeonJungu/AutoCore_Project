# 녹음 기반 시음 음원

`765lt`와 `temerario` 녹음 팩은 [supercar-engine-sound](https://github.com/justinagaudelli-eng/supercar-engine-sound)의 WAV 루프를 사용한다. 각 팩의 `manifest.json`에 원본 제목, 녹음자, 원본 URL, 수정 내역, 매핑 RPM과 원본 저장소 커밋을 보존한다. 원본 녹음 라이선스는 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)이다.

- 765LT 계열 녹음 · Hungarian Supercar Spotters, FiExhaust, Supercars67
- Temerario 녹음 · NOVITEC

원본 프로젝트는 녹음을 일정 RPM으로 조정하고 반복 구간과 음량을 정리했다. AutoCore 시음은 이 루프의 재생 속도와 가속·감속 비율을 변경해 8초짜리 시험 가속음을 만들었다. 다른 차량의 시음이며 SM5의 녹음이 아니다.

이 저장소 아래에서 새로 준비할 때 실행한다.

```sh
python tools/fetch_recorded_audio.py assets/engine-sounds
python -m autocore.sound assets/engine-sounds
```
