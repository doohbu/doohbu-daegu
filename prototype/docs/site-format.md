# 건물 자료 형식 (light-site, version 1)

시뮬레이터가 읽는 건물 자료의 형식이다. 거리뷰로 복원한 단지와 대구 시범 단지를 같은 길로 넣는다.

- 여는 법: 주소 뒤에 `?site=경로/site.json` 을 붙인다. 같은 서버에 있는 파일만 열린다. 붙이지 않으면 단지 찾기가 열린다.
- 예제: [site/data/example/site.json](../site/data/example/site.json) (가상 건물 세 채. `python3 scripts/build_example.py` 로 만든다)
- 읽는 코드: `site/js/site.js`. 값이 빠지거나 맞지 않으면 배너에 까닭을 보이고 열지 않는다.

## 단지 목록 (catalog.json)
단지 찾기는 `site/data/catalog.json` 과, 있으면 `sites/catalog.json` (`serve.py --sites-dir`) 을 읽는다. 찾기는 받은 목록 안에서만 하고 입력한 글자를 밖으로 보내지 않는다.

```json
{"format": "light-catalog", "version": 1, "complexes": [
  {"id": "example", "name": "예제 단지", "aliases": ["연습용 단지"], "address": "가상의 단지", "dongs": 3, "site": "example/site.json", "note": "연습용"}]}
```
`kapt` (K-apt 단지 번호) 가 있으면 이름 목록의 같은 단지와 합친다.

**이름 목록** `sites/index.json` 이 있으면 아직 모델이 없는 단지도 후보에 보인다. `scripts/build_index.py` 가 K-apt 단지 목록으로 만든다: `{"format":"light-index","version":1,"rows":[[번호, 이름, 주소, 동 수 또는 null]]}`.

`partial: true` 는 온전한 단지가 아닌 자료 (연습용, 지역 지도, 한 동짜리) 다. 온전한 단지가 하나라도 있으면 후보에 넣지 않는다.

`dongs` 는 그 자료를 열면 보이는 동 수, `site` 는 목록 파일에서 본 건물 자료의 경로다. 실제 단지에서 나온 자료와 그 목록은 저장소에 넣지 않는다.

## 외벽 단계 (`app_server.py --facade-cmd`)
모델을 만든 뒤 `<명령> <단지 폴더> <단지 번호>` 를 부른다. 명령은 표준 출력에 한 줄 JSON 을 쓴다.
- 진행: `{"text": "사진을 붙이는 중입니다."}`
- 끝: `{"state": "ready", "text": "..."}` (폴더의 `site.json` 이 `mesh` 를 가진 판으로 바뀌어 있어야 한다), 할 것이 없으면 `"none"`, 멈추면 `"failed"`

앱은 상자 모델을 먼저 열고, `ready` 가 되면 단 조명을 그대로 둔 채 겉모습만 바꾼다. 윤곽과 높이는 바꾸지 않는다. 외벽 명령과 사진은 이 저장소에 없다.

## 좌표
- x 는 동, y 는 위, z 는 남이다 (−z 가 북). 단위는 m 다.
- 평면의 점은 `[x, z]` 로 적는다.
- `origin` 에 원점 (0, 0, 0) 의 경도 `lon` · 위도 `lat` · 해발 고도 `alt_m` 을 적는다.

## 보이는 모델과 벽 면은 다르다
- **벽 면** (`walls`) 과 지붕 면은 클릭과 길이를 정한다. 화면에는 그리지 않는다.
- **보이는 모델** (`mesh`) 은 그림일 뿐이다. 발코니 · 창 때문에 깊이가 들쭉날쭉해도 설치에는 영향이 없다.
- `mesh` 가 없는 건물은 벽 면을 그대로 그린다.

## 맨 위

| 이름 | 뜻 |
|---|---|
| `format`, `version` | `"light-site"`, `1` (필수) |
| `id`, `name` | 자료의 식별자 (필수) 와 화면에 보일 이름 |
| `kind` | `"demo"` 면 '실제 건물이 아닙니다' 를 보인다 |
| `notes` | 배너에 그대로 보일 알림 글의 목록. 동 수나 층수가 공공 자료와 다를 때 적는다 |
| `internal` | `true` 면 배너에 '내부 전용' 을 보인다 |
| `source`, `attribution`, `terrain_note` | 자료의 출처, 화면 아래의 저작권 표시, 배너에 붙일 땅 설명 |
| `origin` | `{lon, lat, alt_m}` |
| `ground_y` | 바닥 평면의 높이 |
| `ground` | 항공 사진을 입힌 땅. 아래 '땅'. 없으면 평평한 바닥만 그린다 |
| `scenery` | `[{path}]`. 보이기만 하는 GLB (땅 · 옹벽 · 상가). 조명을 달 수 없다 |
| `roads` | `[{type, points: [[동, 북], …]}]`. 예전 자료와 같은 꼴이라 z 가 아니라 **북** 이다 |
| `buildings` | 아래 표 |

## 땅

`scripts/ground.py` 가 만든다. 앱 서버는 단지를 만들 때 저절로 부르고, 이미 만든 단지에는 `python3 scripts/ground.py --env-file <키 파일> <단지 폴더>` 로 붙인다.

| 이름 | 뜻 |
|---|---|
| `core`, `wide` | 가까운 땅과 먼 땅의 범위 `[서, 북, 동, 남]` (x, z 의 작은 쪽 · 큰 쪽) |
| `step`, `nx`, `nz`, `y` | `wide` 를 덮는 높이 격자. `y` 는 북서쪽부터 동쪽으로 한 줄씩 적는다 |
| `near`, `far` | 사진 `{path, zoom, x, y, nx, ny, box}`. 파일은 `<path><zoom>-<x>-<y>.jpg`, `box` 는 이어 붙인 그림이 덮는 범위 |
| `hides` | 감출 `scenery` 노드의 이름. 자료에 예전 땅 모델이 있을 때 쓴다 |

- 높이는 약 30 m 간격의 SRTM 을 부드럽게 한 추정이다. 계단 · 옹벽 · 지하 진입로는 나오지 않는다. 동 둘레 6 m 는 동 바닥 높이로 고른다.
- 항공 사진에는 높은 건물의 지붕이 옆으로 누워 찍힌다. 단지 동의 자국은 화면에서 찾아 둘레 색으로 메운다. 둘레 건물 · 나무 · 차는 바닥에 찍힌 그대로다.
- 땅을 못 받아도 건물은 평평한 바닥 위에 열리고, 까닭을 `notes` 에 적는다.

## 건물

| 이름 | 뜻 |
|---|---|
| `id` | 이 자료 안에서 하나뿐인 식별자 (필수). 저장한 조명이 이 값으로 건물을 찾는다. 바꾸지 않는다 |
| `source_ids` | 출처별 식별자. 예: `gis_idntfc_no`, `pnu`, `dong`, `osm` |
| `name`, `use` | 이름, 쓰임 |
| `base_y` | 바닥 높이 (필수). `base_source` 에 출처를 적는다 |
| `height` | 바닥에서 옥상 난간 위 끝까지 (필수). 옥탑은 넣지 않는다 |
| `height_source` | `{kind, method}`. 아래 '출처' 를 본다 |
| `roof_height` | 바닥에서 지붕 면까지. 없으면 `height` 와 같다 |
| `floors`, `floors_source` | 층수 |
| `floor_lines`, `floor_lines_source` | 층 선의 높이 (바닥에서 잰 값) |
| `floor_h`, `floor_h_source` | 높이 표에서 온 층 간격 (참고용. 화면에는 쓰지 않는다) |
| `caution` | 모델이 실제와 다르다고 아는 곳. 건물을 고르면 ⚠ 와 함께 보인다 |
| `outline`, `outline_source` | 윤곽 `[[x, z], …]` (필수). 도는 방향은 읽을 때 맞춘다. 조명이 건물을 뚫는지는 이 윤곽으로 본다 |
| `walls` | 벽 목록. 없으면 윤곽의 변마다 하나씩 만든다 (`<건물 id>-w00` …) |
| `mesh` | `{path, base_y, height}`. `path` 는 site.json 에서 본 상대 경로, 나머지 둘은 **모델 파일 안의** 바닥 높이와 높이다 |

`mesh.height` 가 `height` 와 다르면 모델을 세로로 늘이거나 줄여 맞춘다 [규칙]. 그래서 높이를 실측값으로 바꿀 때 GLB 를 다시 만들지 않아도 된다.

## 벽

| 이름 | 뜻 |
|---|---|
| `id` | 자료 안에서 바뀌지 않는 식별자. 예: `101-w03` |
| `a`, `b` | 끝점 `[x, z]`. **밖에서 벽을 볼 때 `a` 가 왼쪽, `b` 가 오른쪽** 이다 |
| `normal` | 바깥쪽 법선 `[nx, nz]` (길이 1). `a` · `b` 의 순서와 맞지 않으면 열리지 않는다 |
| `y0`, `y1` | 벽 아래와 위의 높이 (세계 좌표) |
| `source` | `outline` (윤곽의 변), `streetview` (거리뷰에서 잰 면) 등 |

벽을 잰 값으로 옮기면 윤곽도 같이 옮긴다. 벽이 윤곽보다 안쪽에 있으면 그 벽의 조명은 '건물을 뚫는다' 고 거절된다.

## 출처 (`kind`)

| 값 | 화면 | 뜻 |
|---|---|---|
| `measured` | 실측 | 사진 · 측량에서 잰 값. `method` 에 방법을 적는다 |
| `register` | 대장 | 건축물대장 · V-World |
| `tagged` | 지도 값 | OSM 의 height 처럼 누가 적었지만 잰 방법을 모르는 값 |
| `rule` | 규칙값 | 층수 × 층고 같은 규칙으로 만든 값 |
| `estimated` | 추정 | 어림값 · 기본값 |
| `demo` | 가상 | 예제 |
| `unknown` | 출처 모름 | |

규칙으로 만든 값을 `measured` 로 적지 않는다.

## GLB
glTF 2.0 의 삼각형 메시, PBR 재질, JPEG · PNG 그림을 읽는다. 확장 (Draco · KTX2 등) 은 읽지 않는다. 그림은 파일 안에 넣거나 상대 경로로 둔다. 여러 동이 같은 그림 파일을 가리키면 한 번만 읽는다.

## 예전 자료
`format` 이 없는 파일 (`daegu-1km.json`) 도 그대로 열린다. 점은 `[동, 북]`, 바닥은 0 으로 보고, `height_source` 는 위의 출처로 바꿔 읽는다. 파일을 고칠 필요가 없다.

# 조명 저장 형식 (version 3)

`작업 저장` 이 만드는 파일이다.

| 이름 | 뜻 |
|---|---|
| `site` | 조명을 단 건물 자료의 `{id, name}`. 다른 자료에서 열면 알린다 |
| `type` | `line`, `indirect`, `flood` |
| `points` | 누른 점의 세계 좌표. 라인 2개, 간접 3개 (셋째는 빛의 방향), 투광기 1개 |
| `normal`, `offset` | 붙은 면의 바깥 방향과 벽에서 띄운 거리 (m) |
| `length` | 길이 (m). 투광기는 `null` |
| `colorMode`, `color` | `3000K`, `6500K`, `rgb` 와 화면 색. 3000K · 6500K 의 화면 색은 근사값이다 |
| `front`, `pan`, `elevation`, `angle` | 투광기의 정면, 정면에서 오른쪽으로 돌린 각도, 상향각, 조사각 (도) |
| `buildingId`, `anchors` | 붙은 건물과, 점마다의 벽 위 자리 |

`anchors` 의 한 칸:
- 벽: `{building_id, wall_id, on: "wall", u, v, n, wall_length, wall_height}`. `u` 는 벽 왼쪽 끝에서, `v` 는 벽 아래에서 잰 거리다. `n` 은 벽 면에서 떨어진 거리로 보통 0 이다.
- 지붕: `{building_id, wall_id, on: "roof", u, d, wall_length}`. `d` 는 그 변에서 안쪽으로 잰 거리다.

## 다시 붙이기
1. 벽이 저장할 때와 같으면 세계 좌표를 그대로 쓴다.
2. 벽이 옮겨졌거나 크기가 바뀌었으면 `wall_id` 의 벽에 다시 붙인다. 크기가 다르면 같은 비율의 자리로 간다 [규칙]. 몇 개를 얼마나 옮겼는지 화면에 알린다. **길이도 같이 바뀔 수 있다.**
3. 건물이나 벽을 못 찾으면 세계 좌표에 두고, 붙을 면이 없거나 건물을 뚫으면 목록에 ⚠ 를 붙인다.

## 예전 저장 파일
version 1 · 2 도 열린다. 색은 `rgb` 로 읽어 그대로 둔다. version 2 투광기의 둘째 점 (방향) 은 `pan` 으로 바꾼다. 예전에 건물을 뚫어 설치한 조명은 지우지 않고 ⚠ 를 붙인다.

# 복원 결과 내보내기

```bash
python3 scripts/export_apt3d.py --model <모델 폴더> --outlines <윤곽 json> --out <저장소 밖의 폴더> [--heights 높이표.csv [--heights-kind measured]]
```

- 모델 폴더에는 `buildings/<동>.glb` · `model.glb` · `scene.json` 이 있다.
- 높이 표의 열은 `dong`, `height_m` 이고, 있으면 `method`, `floor_h_m` 도 읽는다. 표에 있는 동만 바뀌고 나머지는 '규칙값' 으로 남는다.
- 표의 높이는 '추정' 으로 적는다. 검증을 통과한 표일 때만 `--heights-kind measured` 를 붙여 '실측' 으로 적는다. 층 선은 높이에 맞춰 같은 비율로 옮긴다.
- `--notes 표.csv` 는 `dong` · `비고` 열만 읽어 `caution` 에 적는다. 높이는 바꾸지 않는다.
- 거리뷰와 V-World 에서 온 값이 들어 있으면 공개 저장소에 넣지 않는다. 도구도 저장소 안으로는 쓰지 않는다.
- 저장소 밖의 폴더는 `python3 scripts/serve.py --site-dir <폴더>` 로 연다.
