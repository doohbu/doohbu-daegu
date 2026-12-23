# HANA LIGHT SIMULATOR — 개발 메모

소개와 켜는 법은 [저장소 첫 화면](../README.md)에 있다.

This is an independent demo project, not a modified SMASH CAU source tree.
It uses OSM buildings/roads around Daegu Station, and a local copy of Three.js installed with npm.

## Codespaces 에서 처음 준비할 때
1. In Terminal create a development branch: `git switch -c lighting-dev` (or `git switch lighting-dev`).
2. Copy the unzipped project content into the repo root; preserve your own LICENSE if any.
3. Run `bash setup.sh`. This installs Three.js and fetches OSM building/road outlines.
4. Run `python3 -m http.server 8000 --bind 0.0.0.0 -d site` if server isn't running already.
5. In Codespaces PORTS, ensure port 8000 is Private, then Open in Browser.
6. When ready: `git add . && git commit -m "Add private 3D lighting prototype" && git push -u origin lighting-dev`.

## Run (V3)
- `python3 scripts/serve.py` opens the simulator on 127.0.0.1 only.
- `python3 scripts/serve.py --sites-dir <folder>` adds a complex list (`catalog.json`) kept outside the repo to the name search.
- `python3 scripts/serve.py --site-dir <folder>` also serves a building set kept outside the repo.
- 건물 자료와 저장 파일의 형식은 [docs/site-format.md](docs/site-format.md) 에 있다.

### 없는 단지를 그 자리에서 만들기
`python3 scripts/app_server.py --sites-dir <folder> --env-file <key file> [--host <내부망 주소>]`
- 후보에서 모델이 없는 단지를 고르면 K-apt (단지 · 동 수) → V-World (위치 · 윤곽) → 건축물대장 (층수) 을 받아 상자 모델을 만들고 연다. 멈추면 단계와 이유를 보인다.
- `<folder>` 에는 `index.json` (`scripts/build_index.py`) 이 있어야 한다. 만든 단지는 `<folder>/auto/` 에 남는다.
- 키 (`DATA_GO_KR_KEY`, `VWORLD_API_KEY`, `VWORLD_DOMAIN`) 는 기록과 화면에 남기지 않는다. 결과는 내부 전용이라 내부망 주소에만 연다.

## Controls (V3)
처음 열면 단지 찾기가 나온다. 이름 · 동네 · 초성으로 찾아 고른다. 화면 위의 안내가 지금 할 일을 단계로 알려 준다.
- 멀리 있는 건물을 누르면 먼저 다가간다. 가까이에서는 누른 자리에 조명을 단다.
- 라인조명: 같은 벽 (또는 지붕) 의 두 점. 두 번째 점을 누르기 전에 길이와 달 수 있는지를 미리 보인다. 건물을 뚫는 자리는 거절하고 까닭을 보인다.
- 간접조명: 두 점 + 빛이 퍼질 방향 한 점.
- 투광기: 한 점.
- 빛: 전구색 3000K (기본) · 하얀색 6500K · 다른 색. 이미 단 조명은 바뀌지 않는다.
- '단 조명' 목록에서 하나를 고르면 고치기 화면이 열린다 (색 · 밝기 · 길이 · 위치, 투광기는 각도와 방향).
- 끌기: 회전, 오른쪽 버튼으로 끌기: 이동, 휠: 확대. 휴대폰은 한 손가락 회전, 두 손가락 확대 · 이동. 작업 저장 · 불러오기는 브라우저 안에서만 한다.

## Tests
`python tests/run_all.py [--shots <folder>] [--site-dir <folder>]` (Python + Playwright Chromium). 이슈 1번 요구와 건물 자료 형식을 실제 마우스 클릭으로 잰다.

## Security
- Codespaces is cloud-hosted, **not an offline private LAN**.
- Codespaces private port means authenticated-only, NOT zero external processing.
- 저장소는 공개다. 키, 받은 공공 자료, 거리 사진, 실제 단지로 만든 모델을 커밋하지 않는다.
- 앱 서버는 이 컴퓨터나 내부망 주소에만 연다.
- Running `setup.sh` downloads `three` from npm and **public OSM data** from Overpass into the Codespace. Browser does not contact them at runtime.
- Do not upload proprietary or customer data if your policy disallows cloud services.

## Limitations
- Buildings are OSM **footprints** extruded to available/estimated heights: not actual facade photos/windows.
- The Daegu 1km data is flat: no DEM elevation or foundation heights. All 202 building heights in it are estimates.
- All length values are model-based estimates, not construction survey lengths.
- Beam effects are illustrative, not photometric or illuminance calculations.
- Some OSM multipolygon relation outlines/courtyards are not included in this V1 parser.
- 1km means 1km x 1km centered on Korail Daegu Station (35.8759306,128.5960528).
- Data acquisition is manual; public Overpass API availability varies.
- If acquisition fails, a prominently labeled **fictional demo** is generated; do not mistake it for Daegu.

## Third-party licenses
- Three.js: MIT license; https://github.com/mrdoob/three.js
- OSM: © OpenStreetMap contributors, ODbL; https://www.openstreetmap.org/copyright

This project's custom code was prepared independently for the user and does not embed SMASH CAU game assets or scripts.
