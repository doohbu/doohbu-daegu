# HANA LIGHT SIMULATOR — Private V1

This is an independent demo project, not a modified SMASH CAU source tree.
It uses OSM buildings/roads around Daegu Station, and a local copy of Three.js installed with npm.

## Setup in your private Codespace
1. In Terminal create a private development branch: `git switch -c lighting-dev` (or `git switch lighting-dev`).
2. Copy the unzipped project content into the repo root; preserve your own LICENSE if any.
3. Run `bash setup.sh`. This installs Three.js and fetches OSM building/road outlines.
4. Run `python3 -m http.server 8000 --bind 0.0.0.0 -d site` if server isn't running already.
5. In Codespaces PORTS, ensure port 8000 is Private, then Open in Browser.
6. When ready: `git add . && git commit -m "Add private 3D lighting prototype" && git push -u origin lighting-dev`.

## Run (V3)
- `python3 scripts/serve.py` opens the simulator on 127.0.0.1 only.
- `python3 scripts/serve.py --site-dir <folder>` also serves a building set kept outside the repo.
- 건물 자료와 저장 파일의 형식은 [docs/site-format.md](docs/site-format.md) 에 있다.

## Controls (V3)
- 라인조명: 같은 외벽 (또는 지붕) 의 두 점. 건물을 뚫는 자리는 거절하고 까닭을 보인다.
- 간접조명: 두 점 + 빛이 퍼질 방향 한 점.
- 투광기: 한 점. 상향각 · 조사각 · 좌우 방향은 설치 목록에서 골라 고친다.
- 색: 3000K (기본) · 6500K · RGB. '다음 설치의 설정' 은 이미 설치한 조명을 바꾸지 않는다.
- 설치 목록에서 조명을 고르면 색 · 밝기 · 돌출 · 위치 · 길이를 고친다.
- 끌기: 회전, 우클릭: 이동, 휠: 확대. JSON 저장 · 불러오기는 브라우저 안에서만 한다.

## Tests
`python tests/run_all.py [--shots <folder>] [--site-dir <folder>]` (Python + Playwright Chromium). 이슈 1번 요구와 건물 자료 형식을 실제 마우스 클릭으로 잰다.

## Security
- Codespaces is cloud-hosted, **not an offline private LAN**.
- Codespaces private port means authenticated-only, NOT zero external processing.
- Do not enable public ports or GitHub Pages. Keep repo Private.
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
