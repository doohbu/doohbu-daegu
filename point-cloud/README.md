# point-cloud — 네이버 거리뷰로 점구름 3D 복원 (도구 모음)

> **상태: 2026-12-23 스냅샷.** 작업 중인 코드다. 거리뷰 사진 · 복원 결과 · 모델 가중치는 이 저장소에 없다.

## 무엇인가

한 아파트 단지 둘레의 거리뷰 파노라마(큐브맵 6면 JPEG)로 3D 형상을 복원해 보는 실험 도구다.
피드포워드 복원 모델(VGGT)로 점구름을 만들고, 촬영 위치(GPS)로 덩어리를 맞춘다. COLMAP SfM 은 대조 기준으로만 돌린다.
복원한 벽 · 윤곽은 공개 지도 자료의 건물 윤곽과 견줘 본다.

## 이 폴더에 있는 것 · 없는 것

- **있는 것:** `tools/` 아래 파이썬 · 셸 도구 338개 (아래 표).
  - `tools/` 는 작업 폴더에서 내보낸 사본이다. 여기서 직접 고치면 다음 내보내기에서 덮인다. 아래 표는 내보낼 때 자동으로 다시 만든다.
  - `tools/spot/` 한 지점 복원: 파노라마 한 장을 여러 방향으로 나눠 깊이를 추정하고 합치는 도구.
  - `tools/building/` 건물 형상: 카메라 자세를 맞추고 벽의 깊이 · 꺾이는 자리 · 높이를 재서 조립하는 도구.
  - `tools/facade/` 외벽 사진: 잰 벽에 원본 사진을 펴서 이어 붙이고 품질을 재는 도구.
  - `tools/ground/` 바닥 판 다듬기, `tools/report/` 보고서용 3D 자료 만들기.
  - 자료 폴더 이름과 단지 이름은 바꿔 적었고, 잰 값이 박힌 도구는 뺐다. 그래서 그대로 돌아가지 않는 도구가 있다.
- **일부러 뺀 것:** 거리뷰 사진, 점구름 · 메시 · 그림 같은 복원 결과, 모델 가중치, 외부 코드(`third_party/`), 가상환경.
  - 거리뷰 사진과 거기서 나온 결과는 올리지 않는다(제3자 서비스의 이용 조건, 얼굴 · 번호판 개인정보 때문). 사진을 쓰려면 먼저 해당 서비스의 이용 조건을 확인할 것.
  - `.gitignore` 가 사진 · 이미지 · 점구름 · 가중치 파일이 실수로 올라가지 않게 막는다.

## 쓰는 것과 라이선스 (2026-11-07 조사 기준, 쓰기 전에 원문을 다시 확인할 것)

- **VGGT** (Meta · Oxford, CVPR 2025): 코드는 VGGT License, 가중치는 CC BY-NC 4.0 (비상업). 가중치는 이 저장소에 없다.
- **COLMAP / pycolmap**: BSD-3.
- `tools/colab/` 의 실험은 TRELLIS 계열 모델을 쓴다. 라이선스는 해당 프로젝트를 따른다.
- 이 저장소의 나머지(원작 SMASH-CAU)는 All rights reserved 이고, 이 폴더의 코드는 그와 무관한 별도 작업이다.

## 도구 (파일마다 머리말 첫 줄)

<!-- tools-table:start -->
| 파일 | 설명 |
|---|---|
| `after_mvs_full.sh` | 단지 전체 MVS (mvs_full.py) 뒤 분석을 차례로: 작은 조각을 조각 0 에 맞추기 → 고친 점검 → 단지 하나로 합친 점검 (조각 0 + 받아들인 조각) → 모으기 → 그림 → 뷰어 파일. |
| `after_sfm.sh` | 전체 SfM 이 끝난 뒤 대조 (6절). 사용: bash after_sfm.sh |
| `after_sfm_all.sh` | 수집 전부 SfM (work/sfm_all, 2026-11-09) 뒤 점검. CPU 만 쓴다 (nice 10). |
| `building/a0_look.py` | (설명 없음) |
| `building/a1_cache.py` | 파노라마마다 벽 점(동 윤곽 4 m 안, 세로면) 과 땅 점(수평면, 반경 14 m). 삼각형을 먼저 거르고 뿌린다. 동까지 거리는 0.25 m 지도로 찾는다. |
| `building/b1_pose.py` | 자세 맞춤 (방위 · 동 · 북 · 카메라 높이). b1_pose.py <시험 동> <출력> [처음 자세] |
| `building/b1_run.py` | 뒷면 재기 차례 (16절 마지막 방법). b1_run.py <동> edges\|depth  설정 = work/back<동>/cfg.json {panels:[[이름,d]], edges:[s…](판 수+1), hand:{번호:{사진:s}}} |
| `building/b2_wide.py` | 208 대강 깊이: 넓게(±3 m) 훑고 쌍별 꼭대기를 봄. z 20–50 |
| `building/b2_zcheck.py` | 벽 평면에 편 사진끼리의 (가로, 세로) 어긋남을 높이 두 구간에서 잰다. 기준 = 그 면의 다른 파노라마들의 평균 (되풀이) |
| `building/b3_tiles.py` | 벽 타일 어긋남 → 구면 묶음 조정. b3_tiles.py <시험 동> <처음 자세> <출력 자세> [되풀이]. 출력 자세 = (방향, 동, 북, 위, 회전행렬 9) — 작은 기울기까지 |
| `building/b4_gauge.py` | 두 자세의 차: 닮음(방위 · 축척 · 이동) 과 남는 것. b4_gauge.py <기준> <대상> [고친 출력]  (고친 출력 = 대상을 기준 틀로 강체로 되돌린 것, 축척은 안 바꿈) |
| `building/c1_plan.py` | (설명 없음) |
| `building/c2_sweep.py` | 벽을 따라 깊이 훑기 (사진 일치도). c2_sweep.py <동> <자세> <면 S\|N\|E\|W> <출력.npz> [무리 0\|1\|2\|held\|all] [z0 z1] |
| `building/c3_show.py` | (설명 없음) |
| `building/chk_corr.py` | (설명 없음) |
| `building/chk_vis.py` | (설명 없음) |
| `building/clib.py` | 시범 단지 공통. 지역 좌표 (동, 북, 위) m, 원점 = outlines.json. 파노라마 축 = (오른쪽, 앞, 위) |
| `building/d0.py` | 앞 · 뒷면 기준 깊이 (메시 벽 점 중앙값). d0.py <동> <자세> → 'S 10.8 N 1.2' |
| `building/d1_relief.py` | 요철: 무리 0·1·2 와 전체(잰 쪽) 를 따로 훑어 깊이 능선 d(s) 를 잇는다 (비터비, 조각별 상수). d1_relief.py <동> <자세> <면> <기준 깊이> <출력> [z0 z1] |
| `building/d2_plot.py` | (설명 없음) |
| `building/d3_panels.py` | 요철 → 조각(판). d3_panels.py <요철 npz> <출력 json>: 능선을 최소 폭 0.8 m, 깊이차 0.2 m 로 나누고, 깊이차 0.3 m 안의 이웃은 한 벽으로 묶는다(값은 따로 남김). |
| `building/e1_ortho.py` | 요철을 따라 편 앞면 (여러 파노라마의 가운데값, 색). e1_ortho.py <동> <자세> <면> <요철 npz> <출력> [z0 z1] : 가로 = s, 세로 = z, 20 px/m |
| `building/e2.sh` | 208동 뒷면을 고친 자세로: e2.sh 스크립트 인자… |
| `building/f1_sky.py` | 윗선: 벽 평면을 위에서 내려오며 처음 하늘이 아닌 높이. SAM 하늘 판(daegu-pilot, 읽기만). f1_sky.py <동> <자세> <면> <요철> <출력> [거리 최소] |
| `building/flib.py` | 동 틀: u = 긴 축 (동쪽), w = 그 왼쪽 (북쪽), 원점 = 윤곽 중심 |
| `building/g1_top.py` | 지붕 위 메시 점 (난간 위 1 m 넘는 것) 을 동 틀로. g1_top.py <동> <자세> <난간 z> <그림> |
| `building/gray.py` | 회색 면 캐시: work/gray/<id>_<면>.npy (uint8 2048², 살짝 흐림). 메모리 맵으로 읽는다 |
| `building/h1_ends.py` | 양 끝 벽: 잰 쪽 메시 점의 평면 (강건). + 벽 앞 땅 z |
| `building/i1_h1.py` | H1: 확인 쪽 메시 벽 점 ↔ 잰 형상(판). i1_h1.py <동> <자세> : 면마다 법선이 그 면을 보는 점의 \|거리\| — 전체와, 파노라마마다 앞뒤 치우침을 뺀 것 |
| `building/i2_mesh_only.py` | 진단: 잰 쪽 메시 점의 깊이 단면(0.25 m 칸 중앙값) 을 벽으로 삼으면 확인 쪽 메시 점과 얼마나 맞나. 그리고 그 단면과 사진 요철의 차 |
| `building/j1_h3.py` | H3: 형상 위에 편 잰 쪽 사진(가운데값) ↔ 확인 쪽 사진 한 장씩. 판 경계(모서리) 둘레 창 2.4 × 6 m 에서 어긋남 (가로, 세로) m. 찾는 범위 ±1.2 m. 모서리가 없는 창(판 가운데) 과 따로. |
| `building/k1_corner.py` | 동 끝 모서리: 앞면 평면에 한 장씩 편 띠 (z 12–24). k1_corner.py <동> <자세> <면> <깊이> <s 가운데> <출력> |
| `building/k2_top.py` | 탑 윗선을 사진 한 장씩: 탑 앞면 평면에 편 띠. k2_top.py <자세> <출력> s:d:z0:z1 … |
| `building/k3_read.py` | 읽기 그림. k3_read.py <동> <출력> <면> 종류:s:d[:z0:z1] … 종류 = c(끝 모서리, z 18–22) \| t(윗선, z0–z1). 가까운 정면 7장, 30 px/m, 가로 6 m |
| `building/k4_joint.py` | 이음 확대: 앞으로 나온 판의 깊이에서, 왼쪽 · 가운데 · 오른쪽에서 본 사진. 100 px/m. k4_joint.py <출력> s:d … |
| `building/l1_tops.py` | 판마다 윗선: 정면에 가까운(\|옆\| < 1.0 × 거리) 파노라마들의 값에서 가장 촘촘한 0.5 m 창. l1_tops.py <동> <면> |
| `building/l2_floors.py` | 층 줄: 남쪽 편 그림(잰 쪽) 의 세로 주기와 위상. 파노라마 세 무리로 따로 |
| `building/l3_back.py` | 탑 뒷면: 잰 쪽 메시의 난간 위 점 가운데 북쪽을 보는 것의 w. l3_back.py <동> <난간 z> <탑 z> u0,u1 … |
| `building/m0_list.py` | 205 · 208동 벽 목록 (면 좌표 s,d) 과 뒷면을 보는 사진 자리. m0_list.py <동> |
| `building/m1_edges.py` | 판 경계 다듬기. ① 탑: 하늘 윤곽이 난간+3.5 m 를 지나는 s (가까운 파노라마) ② 나머지: 편 그림에서 세로 경계가 가장 센 곳 (±0.8 m). m1_edges.py <동> <자세> |
| `building/m1_west.py` | 서쪽 거리 사진 자세: 고친 것과 앞 것의 차, 그리고 두 동 뒷면에서 쓰는 사진과 겹치는가 |
| `building/m2_westeffect.py` | 203동 서쪽 땅 높이에 틀린 서쪽 사진이 준 영향 (h1_ends 와 같은 영역, 읽기만) |
| `building/m3_southcheck.py` | 203동 앞면 땅 높이에 틀린 서쪽 사진이 준 영향 (h1_ends 와 같은 영역, 읽기만) |
| `building/n0_list.py` | 북쪽 판 목록 (면 좌표 s,d) 과 북쪽을 보는 파노라마 목록 |
| `building/n10_diag.py` | 판마다 무리 안 사진 · 쌍: 전체 깊이에서의 상관, 시차 무게. n10_diag.py <판 json> 이름 … |
| `building/n11_iter.sh` | 깊이 → 판 json 의 d 를 갱신 → 다시 (세 번) |
| `building/n12_h3.py` | 판마다: 잰 쪽 사진 가운데값 ↔ 안 쓴 사진 한 장씩의 어긋남. n12_h3.py <판 json> <출력 json> |
| `building/n13_seam.py` | 참고: 세로 홈 벽의 깊이를 가로 이음매(높이 시차)로만. 열 평균의 z 옆모습을 고역 통과 → 쌍별 상관 |
| `building/n14_top.py` | 북쪽 난간 윗선 (x6_tops 와 같은 셈, 북쪽 면). 거리 > 20 m, 옆 22 m 안. n14_top.py <판 json> |
| `building/n16_overlay.py` | 후보의 북쪽 선을 사진 위에. 초록 통과 · 주황 그 밖. n16_overlay.py <출력> <walls.json> id머리:az범위 … |
| `building/n17_look.py` | 여러 사진을 한 평면에 펴서 줄지어 봄. n17_look.py <출력> s0 s1 d z0 z1 px 최대장수 [fit\|all] |
| `building/n18_back.py` | 205 · 208동 뒷면 후보: 뒷면 판 · 옆면 · 끝벽 · 지붕 (205는 S10 오른쪽 끝도) 만 바꿔 cand/ 에 쓴다. K=<동> n18_back.py |
| `building/n19_rows.py` | 이웃한 창 있는 판끼리 창 줄 높이 차 (오른쪽 − 왼쪽, m). 판마다 잰 쪽 사진 가운데값 → 가로 평균 밝기의 z 옆모습 상관. n19_rows.py <판 json> z0 z1 판이름 … |
| `building/n1_look.py` | 좁은 판 확인 그림: 한 평면(d)에 편 사진 한 장씩, z 18–23. n1_look.py <출력> s0 s1 d |
| `building/n20_203b.py` | 203동 후보 2: cand/203_north 에서 W01 아래 끝 (서쪽 땅 −2.21 → −2.46) 과 N16\|N17 (35.48 → 35.45) 만 바꿈 |
| `building/n2_posechk.py` | 북쪽 사진의 자세가 두 파일에서 같은지 |
| `building/n3_depth.py` | 판 전체를 한 평면으로 놓은 깊이 훑기, 가림 뺌. n3_depth.py <판 json> <출력 json> . 판 json: [[이름,s0,s1,d],…] 왼→오 |
| `building/n3_depth_v1.py` | 판 전체를 한 평면으로 놓은 깊이 훑기, 가림 뺌. n3_depth.py <판 json> <출력 json> . 판 json: [[이름,s0,s1,d],…] 왼→오 |
| `building/n4_edge.py` | 북쪽 꺾임: 앞으로 나온 판의 깊이에서 편 사진의 세로 모서리, 사진 한 장씩 (잰 쪽만). n4_edge.py <출력 json> <그림> 이름:s:d …  y2_joint 와 같은 셈 |
| `building/n5_prof.py` | 갈라진 판의 깊이 곡선: 사진 쌍마다 따로, 0.1 m 칸. n5_prof.py 이름:s0:s1:d:dL:dR … |
| `building/n6_strip.py` | 경계 확대: 사진마다 z 10–36 의 세로 가운데값 띠 (층마다 바뀌는 것이 지워짐) + z 19–21 조각. 120 px/m, 눈금 0.1 m. n6_strip.py <출력> s d |
| `building/n7_grid.py` | n6 띠를 경계마다 한 열로. 띠의 대비를 늘림. n7_grid.py <출력> 이름:s:d … |
| `building/n8_big.py` | 색 차가 약한 경계: 사진 한 장씩 크게, 대비 늘림. n8_big.py <출력> s d id머리 … |
| `building/nlib.py` | 뒷면 재기 공통 (환경 변수 K 동, FC 면, BADP 가려진 사진 머리). 판 = (이름, s0, s1, d). 잰 쪽 사진만 (held 는 확인용) |
| `building/nlib_203.py` | 203동 북쪽 다시 재기 공통. 판 = (이름, s0, s1, d). 잰 쪽 사진만 (held 는 확인용) |
| `building/p1_build.py` | 판 · 끝 모서리 · 윗선 → walls.json + <동>.glb. p1_build.py <동> <자세 이름(기록용)> |
| `building/p2_build.py` | 새 동: 앞면(S) + 옥상 · 탑. 뒷면은 잰 판만 measured, 나머지는 unknown(닫기용 깊이). p2_build.py <동>. walls.json 에 그 동만 더한다 (임시 파일 → 이름 바꿈). 203동은 거절한다. |
| `building/p3_build.py` | 새 동: 앞면(S) + 옥상 · 탑. 뒷면은 잰 판만 measured, 나머지는 unknown(닫기용 깊이). p3_build.py <동> (p2 + joints_S). CB=후보 폴더 로 돌린다. walls.json 에 그 동만 더한다 (임시 파일 → 이름 바꿈). 203동은 거절한다. |
| `building/q1_diag.py` | walls.json 으로 H1 · H3 최종. q1_final.py <동> <자세> |
| `building/q1_final.py` | walls.json 으로 H1 · H3 최종. q1_final.py <동> <자세> |
| `building/q2_overlay.py` | 안 쓴 사진 위에 형상의 모서리 선. q2_overlay.py <동> <자세> <출력> |
| `building/q3_overlay.py` | 안 쓴 사진 위에 형상의 모서리 선. q2_overlay.py <동> <자세> <출력> |
| `building/r0_east.py` | 208동 동쪽 큰길 사진: 자리, 처음 자세와의 차, 다른 동 자세 파일과의 차, 각 동까지 거리, 메시 벽 점 수 |
| `building/r1_pose.py` | 208동 뒷면만의 자세: N06–N08 · E01 무늬에 사진 한 장씩 맞춤. r1_pose.py <출력 npz> |
| `building/r2_grid.py` | 넓은 경계 그림 (±2 m). 위 띠 = z 구간의 세로 가운데값 (대비 늘림), 아래 = 그 구간 사진. r2_grid.py <출력> z0 z1 이름:s:d … |
| `building/r4_depth.sh` | 깊이 세 번 되풀이 (17절과 같음), DMAX 48 판정 · 62 참고 |
| `building/run.sh` | 모든 도구는 이것으로 돌린다: 메모리 상한 7 GB (넘으면 이 작업만 죽는다), 스왑 0, 일꾼 4, nice 10. 시작 전에 남은 메모리 12 GB 미만이면 그만둔다. |
| `building/s1_count.py` | 면마다 정면 자리 수: 벽을 따라 1 m 마다, 35° 안 · 벽에서 8–60 m · 다른 동(이웃 건물 포함) 윤곽에 안 가린 파노라마. 나무 · 높이 가림은 보지 않는다. 자리는 색인 위치 |
| `building/s3_par.py` | 난간 윗선 (하늘→흰 띠 기울기의 봉우리) 과 층 간격 · 층 줄 위상을 판 · 사진마다. 판의 깊이는 walls.json 그대로. s3_par.py <출력 그림> |
| `building/sba.py` | 구면 묶음 조정 (청림동 height-eval/tools/ba.py 사본, 잔차 단위 = 각 x 1024 px) |
| `building/stageA.sh` | 한 동의 자동 단계. stageA.sh <동>. 모두 run.sh (상한 7 GB) 안에서 차례로 |
| `building/stageB.sh` | 새 자세로 한 동의 자동 단계 (자세 맞춤 없음). stageB.sh <동> [자세 파일] |
| `building/stageC.sh` | 각 보정을 넣은 자동 단계 (stageA 뒤). stageC.sh <동> [z0 z1 (요철을 훑는 높이, 기본 8 28)]. 평평한 벽 → 보정 1 → 요철 → 보정 2 → 요철 |
| `building/t1_patch203.py` | 203동 동쪽 끝 난간 44.0 → 43.7, 층 간격 2.690 → 2.678. 앞 값을 남긴다 |
| `building/t2_patch_t4.py` | 203동 넷째 탑 옆 · 뒷면 바닥 44.0 → 43.7 (동쪽 끝 지붕에 맞춤) |
| `building/t3_see.py` | 틈 검사: 알려 온 방위 · 각도에서 넷째 탑 바닥 띠를 광선으로. 203.before-t4.glb 와 견줌 |
| `building/t4_joint.py` | (설명 없음) |
| `building/t5_joint78.py` | (설명 없음) |
| `building/u1_import.py` | 새 자세 → pose_<동>.npz. u1_import.py <자세 파일> <동> |
| `building/v0_edges.py` | 세로 모서리 자동 고르기 → work/vedges_<동>.json. v0_edges.py <동> <자세> <판 json> <왼끝> <오른끝> |
| `building/v1_front.py` | 벽 정면 원근 보기. 203동 네 방향에서 먼 사진. v1_front.py <출력> 동 [거리범위] |
| `building/v1_lean.py` | 세로 모서리의 기울기. measure(k, P, edges) → 줄마다 (사진, 모서리, tanθ, 거리, 전체 · 아래 · 위 기울기). v1_lean.py <동> <자세> → 확인 쪽 · 맞춤 쪽 표 |
| `building/v2_common.py` | 공통 각(맞춤 쪽 모서리) ↔ 사진별 각(층 줄) 을 세 번 번갈아 푼다. v2_common.py <동> <입력 자세> <출력 자세 (.npz)> |
| `building/v2_faces.py` | 동마다 긴 두 면을 정면 원근으로 (앞면 고르기). v2_faces.py <출력> 동 … |
| `building/v3_check.py` | (설명 없음) |
| `building/v4_height.py` | 땅–윗선 높이가 두 자세 사이에서 얼마나 바뀌나 (같은 화소의 광선). v4_height.py <동> <자세1> <자세2> <땅 z> 이름:s:d:z … |
| `building/v5_unc.py` | 높이 불확실도만 키운다 (형상 · 자세 불변). RESULT 15-1절 |
| `building/w1_lines.py` | 층 줄을 층마다. 등간격을 가정하지 않는다. w1_lines.py <동>: 발코니 판의 띠 (폭 2.4 m) 를 사진 한 장씩 펴고, 앞 표의 줄 ±0.75 m 에서 기준 무늬(낮은 층들의 평균 단면) 와 가장 잘 맞는 밀림을 찾는다 |
| `building/w3_apply.py` | 층 줄을 층마다 잰 값으로 (한 동). w3_apply.py <동>. w2_apply 와 같은 셈 |
| `building/x0_boot.py` | 각 보정의 시작 형상. x0_boot.py <동> <자세> <d0> [요철에서 나온 판 json]: 앞면 판(없으면 평평한 하나) + 층 줄 (간격 2.66 고정, 위상만 사진에서) → CB/walls.json |
| `building/x1_tilt.py` | 사진마다 기울기를 1–15층 층 줄로. x1_tilt.py <동> <입력 자세> <출력 자세> |
| `building/x2_wide.py` | 진단만. 사진마다 1–15층 세로 무늬 (z 4–39) 가 다른 사진의 평균과 얼마나 어긋나는지 ±3.5 m 에서. x2_wide.py <동> <자세> <사진 앞글자,…> |
| `building/x3_bands.py` | 진단만. 사진마다 1–15층 세로 무늬 (z 4–39) 가 다른 사진의 평균과 얼마나 어긋나는지 ±3.5 m 에서. x2_wide.py <동> <자세> <사진 앞글자,…> |
| `building/x4_seam.py` | 45° 이음매 눈 확인. x4_seam.py <동> <자세> <출력> 앞글자:s:d … |
| `building/x5_shift.py` | 보정으로 윗선 높이가 얼마나 움직이나 (같은 화소의 광선을 두 자세로). x5_shift.py <동> 이름:s:d:z … |
| `building/x6_tops.py` | 윗선 자동 읽기: 하늘 (파랑 > 빨강 + 여유) 이 끝나는 높이, 가운데 1.6 m 열들의 중앙. x6_tops.py <동> <자세> 이름:s:d:z0:z1 … |
| `building/x7_east.py` | (설명 없음) |
| `building/y10_lean.py` | 공통 기울기: 세로 모서리의 밀림 ds/dz = tanθ·L + 사진별 좌우 기울기 r_p. L = 벽이 위로 갈수록 앞으로 나와 보이는 정도 (m/m). y10_lean.py <동> <자세> s:d … |
| `building/y1_patch203.py` | 203동 동쪽 난간 43.7 → 43.9, 넷째 탑 51.85 → 52.07 (각 보정값, RESULT 13-2 · 14절). 윗선 불확실도에 공통 치우침 가능성을 더한다 |
| `building/y2_joint.py` | 꺾임 자리: 앞으로 나온 판의 깊이에서 편 사진의 세로 모서리. y2_joint.py <동> <자세> <출력 json> <그림> 이름:s:d … |
| `building/y3_cov.py` | 앞면 앞의 사진 자리: y3_cov.py <동> <자세> <d0>: s 칸 10 m 마다 거리별 장수 (무리 0 · 1 · 2 · 확인) |
| `building/y4_plan.py` | 앞면 윤곽과 메시 벽 점의 깊이 (s 5 m 마다). y4_plan.py <동> <자세> |
| `building/y5_rl.py` | (설명 없음) |
| `building/y6_twr.py` | 탑의 뒷면 자리: 난간 위 메시 점의 w. y6_twr.py <동> <난간 z> u0:u1 … |
| `building/y7_h2.py` | H2 길이를 판 json 에서 바로. y7_h2.py <json> <w0> <w1> |
| `building/y8_twtop.py` | 탑 꼭대기의 좌우 끝: 하늘과의 경계, 사진마다. y8_twtop.py <동> <자세> 이름:s0:s1:d:z0:z1 |
| `building/y9_track.py` | 세로 모서리를 높이 구간마다 따라간다 (사진의 좌우 기울기 확인). y9_track.py <동> <자세> <면 깊이 d> <s> <그림: 0\|파일> 앞글자… |
| `building/z1_merge.py` | 등급이 난 동을 cand/ → walls.json · GLB 로. z1_merge.py <동> <통과\|보기용> <H2 %> <H3> <H4> (윗선 벌어짐은 picks/read_<동>.json 에서) |
| `cam_height.py` | 카메라 높이 (파노라마 중심 − 그 아래 길 면) 를 MVS 점에서 잰다. 촬영 날짜마다 차 · 거치대가 같으면 높이도 같으니, 축척을 모르는 조각의 축척을 정하는 자로 쓴다. |
| `cam_height_dm.py` | 카메라 높이 (파노라마 중심 − 그 아래 길 면) 를 MVS 깊이 지도 (2단계, geometric) 에서 잰다. 합친 점보다 길 면 점이 훨씬 많다. |
| `chain_sfm_all.sh` | 수집 전부 SfM (2026-11-09): 1단계 (특징 · 짝, GPU, run1) 가 끝나면 2단계 (지도, CPU, run2) 와 뒤 점검 (after_sfm_all.sh) 을 잇는다. |
| `cmp_strip.py` | 사진 띠와 모델 띠를 위아래로 붙인 내부 점검 그림 (front 방위 = heading + 보정 가정). 사진이 들어가므로 private/ 에만 둔다. |
| `colab/run_trellis.py` | (설명 없음) |
| `colab/run_trellis.sh` | (설명 없음) |
| `colab/trellis_after_setup.sh` | setup_v2 (+ continue) 뒤 VM 에서 고친 것. 2026-11-07 120동 생성은 이 순서로 돌았다. 기록: /content/fix.log |
| `colab/trellis_setup.sh` | Colab VM 에서 TRELLIS.2 환경 만들기 (공식 setup.sh 를 micromamba Python 3.10 · CUDA 12.4 환경 안에서). 기록: /content/setup.log |
| `colab/trellis_setup_v2.sh` | Colab VM 에서 TRELLIS.2 환경 (v2): CUDA 12.4 · gcc 12 를 고정 (v1 은 conda-forge nvcc 13.5 · gcc 15 가 잡혀 torch cu124 와 안 맞아 확장 빌드가 모두 실패). |
| `colab/trellis_setup_v2_continue.sh` | setup_v2 --test-only 로 만든 환경 (t2b: CUDA 12.4 · gcc 12 · torch 2.6 · flash-attn · nvdiffrast) 에 TRELLIS.2 나머지를 깐다. 기록: /content/setup_v2c.log |
| `compare_mvs_runs.py` | 두 단지 전체 MVS 판의 동 값 견주기 (2026-11-09, 12절: 11절 work/mvs_full ↔ 수집 전부 work/mvs_all). 숫자만. |
| `compare_walls.py` | 두 facade_check 결과의 같은 벽 (동 + 변 가운데 자리) 의 입면 자리를 견준다. |
| `cube.py` | 큐브맵 면 ↔ 원근 카메라 · 지역 좌표 공용 함수 (네이버 거리뷰 큐브맵, face_check.py 로 확인한 표준 십자 배치). |
| `da3_spot.py` | 15절: 한 파노라마 자리에서 회전만 다른 뷰를 큐브맵에서 다시 그려 DA3 에 한꺼번에 넣는다 (내부 전용). |
| `da3_spot_compare.py` | 15-5절: 한 파노라마의 RGB-D (da3_spot_rays.py 의 rgbd.npz) 를 둘레 실제 사진 자리로 투영해 그 사진과 견준다 (내부 전용). |
| `da3_spot_fuse.py` | 15절: da3_spot.py 의 회전 뷰 깊이를 한 틀로 합친다 → 점 (v5 좌표) · 점검 수치. 내부 전용 (사진 색 점). |
| `da3_spot_rays.py` | 15-4절: 회전 뷰 (예: 5° 간격 216장) 의 DA3 깊이를 광선마다 모아 합친다 → 점 (v5 좌표) · 점검 수치. 내부 전용 (사진 색 점). |
| `da3_spot_split.py` | 15-5절 보이기용: 실제 사진 한 장을 반으로 나눠 왼쪽은 원래 사진, 오른쪽은 한 파노라마 RGB-D 를 그 사진 자리로 다시 그린 것 (내부 전용). |
| `depth_to_faces.py` | 15-8절: 회전 뷰 깊이 (depthpro_spot.py · da3_spot.py 의 da3.npz) 를 원래 큐브 면 화소마다 모아, 사진과 같은 해상도의 깊이 지도로 만든다 (내부 전용). |
| `depthpro_spot.py` | 15-7절: 한 파노라마의 회전 뷰를 Depth Pro (Apple, 1536 px 미터 깊이) 로 돌린다. da3_spot.py 와 같은 뷰 · 같은 저장 형식이다 (내부 전용). |
| `eval_sfm.py` | SfM 결과 점검: 등록 비율 · 재투영 오차 · 중력 (수평) · GPS 와 맞춤 · 방위 차 · 카메라 높이 · v5 모델 면까지 거리. |
| `facade/bake.sh` | 굽기만 다시. 사용: bake.sh <자세> <동> "<벽>" [fc_make 인자] |
| `facade/band.py` | 구운 벽 그림에서 갈색 · 분홍 띠의 윗선 높이 z 를 판마다 낸다 (붉은 정도가 아래로 갈수록 뛰는 곳, z 5–13 m). 사용: band.py <면 json> <면> <이름> |
| `facade/cams.py` | 면 앞의 사진 자리 (앞 거리 · 벽 따라) 와 판 목록. 사용: cams.py <면 json> <면> <자세> |
| `facade/check_glb.py` | 묶은 GLB 를 다시 읽어 형상과 사진이 그대로인지 보고, 정한 시점에서 그린다. 사용: check_glb.py <glb> <형상.glb> <판 폴더> <out.jpg> <방위°> <내려본각°> <거리> [배경 0 = 분홍] |
| `facade/clean.py` | 접힌 벽 다듬기 (지우기만): 판 위 끝 · 탑 옆의 하늘, 아래층의 나뭇잎 칸, 떨어진 조각을 투명으로 만든다. |
| `facade/cut_panels.py` | 접힌 벽 그림을 판 id 마다 잘라 0–1 UV 에 맞는 PNG 로 낸다. 사용: python -I cut_panels.py <면 json> <그림 폴더> <이름> <out> <뺄 id,…> |
| `facade/faces_from_walls.py` | walls.json 의 정면 판 (panel · end) 을 면마다 '접힌 벽' 으로 묶는다. 자세도 도구 형식으로 바꾼다. 공식 높이는 읽지 않는다. |
| `facade/fc.py` | 외벽 사진 입히기 공용. 자세 npz (pids · R 세계→파노라마 · C) · 사진 폴더 · 윤곽 json 의 rings 만 읽는다 (공식 높이 항목은 읽지 않는다). |
| `facade/fc_eval.py` | 잣대: 이음매 어긋남 · 세밀함 · 채움 · 눈 확인 표본. 사용: python -I fc_eval.py <자세> <작업> <동> <벽,…> <out> [--n 120] [--seed 0] |
| `facade/fc_held.py` | 빼 둔 사진과 견주기: 입힌 벽을 그 사진 시점으로 그리고, 벽 위 2 m 조각의 정규상관과 밀림을 낸다. 사용: python -I fc_held.py <자세> <동> <벽> <사진 앞 8자> <out 접두> |
| `facade/fc_make.py` | 벽 하나: 맞춘 사진들에서 칸마다 한 장을 골라 잇고 굽는다. 사용: python -I fc_make.py <자세> <작업 폴더> <동_벽> <out 폴더> [--top <난간 높이>] [--res 0.025] [--tau 14] [--color 1] |
| `facade/fc_prep.py` | 벽 하나: 평면 자리 → 후보 사진 → 5 cm 로 펴기 → 벽 안 맞춤. 사용: python -I fc_prep.py <자세> <동> <벽 번호> <작업 폴더> [--off <m>] [--h1 50] [--ncam 14] [--hold <번호,…>] |
| `facade/fig_user.py` | 사용자에게 보일 그림: 왼쪽 원본 사진 (판을 만들 때 쓰지 않은 사진), 오른쪽 입힌 벽을 같은 자리에서 본 것. 사용: python -I fig_user.py <held 접두> <out.jpg> |
| `facade/floors.py` | 벽 그림의 층 줄 (흰 띠 아래 끝) 을 walls.json 의 floor_lines_z 와 층마다 견준다. 사용: floors.py <동> <면 json> <그림 이름, 예: 208w> |
| `facade/joints.py` | 깊이가 0.2 m 넘게 바뀌는 이음마다 양쪽 창 줄의 높이 차를 잰다 (이음에서 0–0.3 · 0.3–0.6 · 0.6–0.9 m 떨어진 0.3 m 띠, 1.34 m 마다 1.4 m 창). 사용: joints.py <면 json> <이름> [면 S] |
| `facade/joints_win.py` | 깊이가 바뀌는 이음의 양쪽에서 가장 가까운 창 띠 (폭 0.3 m) 끼리 층마다 높이 차 (오른쪽 − 왼쪽, m, + = 오른쪽이 높다) 를 잰다. joints.py 는 이음 바로 옆 띠만 써서 기둥이 있으면 못 잰다. |
| `facade/lines.py` | 사진마다 벽에 편 그림의 층 이음 줄 (가로로 이어진 어두운 줄) 과 갈색 띠 윗선의 높이 z. 줄 간격도 낸다. 사용: lines.py <면 json> <면> <꼭대기> <자세> <x0> <x1> <사진,…> |
| `facade/low_cells.py` | 아래층 (땅 위 12 m 아래) 표본 120칸 (씨앗 3). 사용: low_cells.py <이름> <out.jpg> |
| `facade/make_glb.py` | 형상 GLB 에 통과한 판 사진을 붙여 GLB 하나로 묶는다. 빈 곳 · 통과하지 못한 벽 · 지붕은 옅은 회색 (205). 형상은 바꾸지 않는다. |
| `facade/pitch.py` | (설명 없음) |
| `facade/plan.py` | 동마다 9 m 넘는 벽 목록과 빼 둘 사진 (가장 큰 벽 앞 25–40 m, 가운데 둘째로 가까운 것) 을 정한다. 사용: python -I plan.py <자세> |
| `facade/pose_zfix.py` | 한 면만의 따로 된 자세: 벽에 편 그림의 높이 z 가 z' = z1 + (z − z0)·s 로 가도록 사진마다 회전 · 자리를 고친다 (자리에는 0.5 · 0.5 · 1.5 m 의 벌). |
| `facade/pre.py` | 다듬기 전 확대 그림: 아래 14 m 와 난간 둘레. 사용: pre.py <이름> <난간 높이 (땅 위)> <줄 수> <out 접두> [면 S] |
| `facade/render_model.py` | walls.json 의 72면에 판 그림을 붙여 정한 시점에서 그린다 (z-버퍼). 사용: python -I render_model.py <walls.json> <동> <판 폴더> <out.jpg> <방위°> <내려본각°> <거리> [가로 화각] |
| `facade/rot_align.py` | 한 면만의 따로 된 자세: 기준 사진을 벽에 편 그림에 다른 사진들을 SIFT 로 맞추고, 사진마다 회전만 고친다 (자리는 그대로). 다른 면의 자세는 바꾸지 않는다. |
| `facade/ruler.py` | 벽마다 위쪽 8 m 에 높이 눈금을 붙인다 (난간 높이 읽기). 사용: python -I ruler.py <동> <번호,…> <그림> |
| `facade/ruler_all.py` | 여러 동의 위쪽 (58–38 m) 을 작게 모아 1 m 눈금으로 본다. 사용: python -I ruler_all.py <그림> <동_벽 …> |
| `facade/run.sh` | 이 폴더의 도구를 돌리는 껍데기: buildings/tools/run.sh 와 같은 규칙 (남은 메모리 12 GB 미만이면 그만둠, 상한 7 GB, 스왑 0, nice 10). 사용: tools/run.sh <도구.py \| 셸.sh> <인자 …> |
| `facade/run_face.sh` | 접힌 벽: 맞춤 + 굽기. 사용: run_face.sh <자세> <이름 (폴더)> <면 json> <면> <꼭대기> <뺄 사진> [단단함] · 환경 변수 EXP · EXM: 맞춤 · 굽기에 더할 인자 |
| `facade/run_final.sh` | walls.json 의 벽면 자리 + 좋은 자세로 굽기. 사용: run_final.sh <자세> <동> "<벽>" <뺄 사진> <작업> <단단함> |
| `facade/run_tower.sh` | 사용: run_tower.sh <자세> <동> "<벽 번호들>" <뺄 사진 앞 8자,…> [옥상 높이] : 벽마다 맞춤 → 굽기 → 줄인 그림 |
| `facade/sheet.py` | 여러 벽을 나란히. 사용: python -I sheet.py <동> <번호,…> <그림> [배율 0.5] |
| `facade/subface.py` | 면 json 에서 이어진 판 몇 개만 떼어 새 면 json 을 만든다 (자리의 원점을 옮긴다). 사용: subface.py <면 json> <면> <id,…> <out json> [손 목록 in] [손 목록 out] |
| `facade/view.sh` | 사용: view.sh <동_벽> <그림> : 입힌 벽 (분홍 = 빈 곳) 을 줄여 본다 |
| `facade/walls_off.py` | walls.json (height-eval) 의 판으로 내 벽마다 평면 밀림 · 땅 · 난간 높이를 낸다. 공식 높이는 읽지 않는다. 사용: python -I walls_off.py <동> |
| `facade_check.py` | 입면 면 자리 · 높이 점검 (변 단위). 입력: 맞춘 점 npz (P, C), vworld_outlines.json, v5 scene.json. |
| `face_check.py` | 큐브맵 6면의 이음매 점검 — 면 화각이 90° 인지, 위 · 아래 면이 어떤 방향으로 붙는지. |
| `faces_points.py` | 15-8절: depth_to_faces.py 가 낸 면 깊이에서 뷰어용 점을 다시 고른다 (내부 전용, 사진 색). |
| `ffm_chunks.py` | 네이버 거리뷰 → 새 피드포워드 모델 (VGGT-Ω · Depth Anything 3) 덩어리 추론 (내부 전용). |
| `ffm_heading.py` | 덩어리마다 맞춘 방향을 10절 COLMAP 과 견준다 (MapAnything 시험 RESULT.md 의 '방향 − COLMAP' 칸과 같은 계산). |
| `ffm_rig_views.py` | 한 파노라마 12뷰의 회전 일관성을 뷰마다 잰다 (참값이 정확히 알려진 자세 시험). |
| `ffm_tmux.sh` | 새 피드포워드 모델 시험 → 평가 (내부 전용). 33곳 시험 길, VGGT var_view12 · MapAnything 과 같은 덩어리 (12뷰 · K=4 · 씨앗 15 m). |
| `ffm_vo_watch.sh` | VGGT-Ω 가중치 승인 기다림 → 받기 → ffm_tmux.sh (VGGT-Ω 판을 더 돌리고 모든 판을 다시 평가). 내부 전용. |
| `fig_face_depth.py` | 15-8절: 사진 면 (2048×2048) 해상도의 깊이를 사진과 화소 단위로 견준다 (내부 전용 그림은 사진이 들어간다). |
| `fig_mvs_coverage.py` | 보고서 그림 (12절): 두 MVS 판의 점 덮임을 위에서 본 형상만으로 견준다 (사진 색 없음). |
| `fig_mvs_full.py` | 보고서 그림: 단지 전체 MVS 로 잰 동별 층 간격 (수치만, 사진 없음). |
| `fig_register.py` | 15-10절 그림: 여러 파노라마 DA3 점의 수평 단면 (땅 위 0.8–2.0 m) 을 위에서 본다. 자세 판마다 한 칸, 점 색은 촬영 시기 (형상만, 사진 색 없음). |
| `fig_report.py` | 보고서 그림 (형상 · 수치만, 사진 없음). 사용: ~/apt-recon/venv/bin/python -I fig_report.py <그림 이름> [인자 …] |
| `fig_slab.py` | 벽 단면 그림: 한 벽 (동 + 변) 둘레 점의 '윤곽에서의 부호 거리 × 높이' 를 근거마다 작은 그림으로. 형상만. |
| `fig_tex_ground.py` | 14절 그림: 땅 사진 덮임 (1 m 칸 비율) 과 동 바닥 높이 차 (사진 틀 − v5). 사진 색은 쓰지 않는다 (덮임 · 숫자만). |
| `fig_topdown.py` | 15-9절: spot_topdown.py 결과 그림 · 14절 땅 텍스처와 대조. 사용: ~/apt-recon/venv/bin/python -I -W ignore tools/fig_topdown.py <mode> … |
| `fig_trellis.py` | 보고서 그림: 120동 중간 높이 단면 (바닥 + 15–25 m) 에서 TRELLIS.2 생성 메시 · 잰 점 (MVS · VGGT) · V-World 윤곽. 형상만 (사진 · 텍스처 없음). |
| `figstyle.py` | 보고서 그림 공용 스타일 (dataviz 기준 팔레트: 범주 고정 순서, 연속 = 파랑 한 색조, 부호 = 파랑 ↔ 빨강 + 회색 가운데). |
| `floor_period.py` | 입면 점의 높이 분포 주기 (층높이) 를 자기상관으로 잰다. facade_check 와 같은 변 · 같은 벽 앞 땅 규칙. |
| `frag_apply.py` | frag_register.py 의 고침 (축척 · 방향 · 자리) 을 조각 MVS 점과 파노라마 자리에 적용하고, 벽 · 높이 · 층 간격 점검을 다시 돌린다. |
| `frag_register.py` | 작은 SfM 조각의 MVS 점을 조각 0 의 MVS 점에 맞춰 축척 · 방향 · 자리를 고친다 (같은 벽 · 땅을 서로 맞춤). 숫자만. |
| `full_mvs_compare.py` | 전체 실행 점구름을 11절 단지 MVS 와 견준다 (VGGT · VGGT-Ω 전체 실행, 내부 전용). |
| `fuse_at_q.py` | 덩어리 그래프 맞춤 (graph_sim3.npz) 은 그대로 두고, 깊이 신뢰도 분위만 바꿔 합친 점구름을 다시 뽑는다 (점 고르기 시험, 내부 전용). |
| `fused_points_level.py` | 15-10절: spot_register.py 의 fused_<판>.npz 를 위에서 본 뷰와 같은 연직으로 돌려 뷰어용 점으로 만든다 (내부 전용: 사진 색). |
| `gpu_share_guard.sh` | 과열 · ComfyUI 양보 멈춤 (thermal_guard.sh 에 ComfyUI 큐 확인을 더한 것). |
| `ground/cq.py` | 시범 단지 (또는 다른 단지) 판 품질 도구의 공용. 자세 npz (pids · R 세계→파노라마 · C) · 판 폴더 (heights.npz, mesh_topdown.py 꼴) · 사진 폴더를 인자로 받는다. |
| `ground/cq_apply.py` | 2단계: 후보에 거르기를 걸어 새 이긴 카메라 판을 만든다. 사용: python -I cq_apply.py <자세> <판> <사진> <cand 폴더> <out.npy> [--rules 123] [--rmax 18] |
| `ground/cq_blend.py` | 3단계: 카메라마다 RGB 이득을 풀고 (다섯 묶음 뺀 검증), 저주파만 이웃 카메라와 섞은 5 cm 땅 판을 굽는다. |
| `ground/cq_cand.py` | 2단계: 땅 칸마다 보이는 카메라 후보 (가까운 순서 6곳) 를 뽑고, F1 가림 · F2 가림판 · F3 물체 둘레로 거른다. |
| `ground/cq_eval.py` | 2단계 판정: 규칙마다 띠별 틀린 칸 · 바른 칸 손실을 넓이 무게로 낸다. 사용: python -I cq_eval.py <cand 폴더> <key.npz> <judge.json> [--re <바뀐 칸 재판정 json {규칙: 번호 → W/A/O}>] |
| `ground/cq_sheet.py` | 틀린 칸 표본 그림. 사용: python -I cq_sheet.py <자세> <판> <사진> <out 접두> --seed 0 [--rgb <땅 그림>] [--win <이긴 카메라 npy>] [--only <번호 목록>] |
| `ground/cq_tab.py` | 판정에 띠를 붙인다. 사용: python -I cq_tab.py <key.npz> <judge.json> [--win <새 이긴 카메라 npy>] |
| `ground_align.py` | 15-10절: 땅 맞춤 (판 G) — 파노라마마다 땅 판의 길 표시 짝으로 수평 이동 · 방위를, 땅 면 높이 겹침으로 높이 · 기울기를 푼다 (내부 전용 자료). |
| `ground_match.py` | 15-10절: 파노라마마다 만든 땅 판 밝기 (multi_topdown.py 의 ground_gray4.npz, 4 cm) 에서 길 표시를 SIFT 로 짝지어 두 땅 판의 밀림을 잰다. |
| `gs/spot_render.py` | 15절: 한 자리 3DGS 를 여러 시점에서 그려 본다 (내부 점검용 — 사진에서 나온 색이라 그림은 work/ · scratchpad 에만 둔다). |
| `gs/spot_train_tmux.sh` | 15절: SXE-8TBCNqMLn0QonR2xRg 자리 3DGS 학습 (tmux 'gs-spot'). ComfyUI 와 GPU 를 나눠 쓴다 (gpu_share_guard). |
| `gs/train_gs_mask.py` | 3DGS 학습 (gsplat 1.5). prep_colmap.py 결과를 받아 학습하고, 학습에 안 쓴 뷰(이름순 매 --test-every 번째)로 |
| `gs_to_viewer.py` | 3DGS 표준 PLY → viser 용 npz (v5 좌표). 사용: ~/apt-recon/venv/bin/python -I gs_to_viewer.py <point_cloud.ply> <eval_0.json> <out.npz> [--max 1500000] |
| `link_panos_all.py` | 수집 전부 (all-index.csv, 1,456곳) 의 파노라마 폴더를 한 폴더에 심볼릭 링크로 모은다 (원본은 읽기만). |
| `local_scale.py` | 조각 0 안의 지역 축척 점검: 층 간격을 잰 벽 둘레의 파노라마로 COLMAP 축척을 잰다. 숫자만. |
| `mapany_chunks.py` | 네이버 거리뷰 → MapAnything (Apache-2.0 가중치) 덩어리 추론. 덩어리 · 뷰 · 저장 형식은 vggt_chunks.py 와 같다 (vggt_align.py 가 그대로 읽는다). |
| `mapany_eval.py` | MapAnything 시험 평가: 덩어리 결과 폴더마다 같은 잣대로 잰다 (VGGT 기준 폴더도 함께). |
| `mapany_tmux.sh` | MapAnything 시험 (Apache 가중치, 33곳 시험 길, VGGT var_view12 와 같은 덩어리: 12뷰 · K=4 · 씨앗 15 m) → 평가. |
| `mapany_viewer_prep.py` | MapAnything 시험 판 → 8793 뷰어 층 (내부 전용). 결과 파일은 읽기만 하고 work/viewer/ 에 새로 쓴다. |
| `merge_sfm.py` | SfM 모델 여러 개 (조각) 를 조각마다 eval_sfm.py 로 맞춘 뒤 (중력 + GPS), 점 · 카메라를 하나로 모은다. |
| `multi_topdown.py` | 15-10절: 정합한 여러 파노라마의 DA3 면 깊이로 위에서 본 정사 영상을 만든다 (내부 전용: 사진 색). |
| `mvs_all_tmux.sh` | 수집 전부 MVS (2026-11-09): work/sfm_allg 의 조각 → work/mvs_all. 설정은 11절 (work/mvs_full) 과 같다 (1600 px, 원본 6장, 공유 점 8). |
| `mvs_color_fusion.py` | PatchMatch 뒤: 작업 폴더 영상을 컬러 사본으로 바꿔 합치기만 다시 → v5 좌표 npz (뷰어용). |
| `mvs_fix_workspace.py` | mvs_test 작업 폴더 고치기: (1) 영상 링크 → 회색조 JPEG 사본, (2) patch-match.cfg · fusion.cfg 를 작업 폴더 영상끼리의 짝으로. |
| `mvs_full.py` | 단지 전체 MVS (COLMAP PatchMatch, CUDA). SfM 조각마다 작업 폴더 → 깊이 지도 → 합친 점 → v5 좌표 npz. |
| `mvs_full_merge.py` | 조각별 MVS 점 (work/mvs_full/m<id>.npz, v5 좌표) 을 뷰어용 한 파일로. 겹친 조각은 그대로 겹쳐 둔다 (맞춤 차가 보이게). |
| `mvs_full_summary.py` | 단지 전체 MVS 결과 모으기: 조각마다 잰 층 간격 · 높이 · 벽 자리를 동별로 모으고, 같은 동을 본 조각끼리 견준다. 숫자만 (사진 없음). |
| `mvs_run.py` | 고친 작업 폴더에서 PatchMatch → 합치기만. 사용: venv-mvs/bin/python -I mvs_run.py <작업 폴더> [--max-size 1600] |
| `mvs_test.py` | 시험 구역 밀집 복원 (COLMAP PatchMatch, CUDA). 자세 = 전체 SfM 모델 0 (정밀, 재투영 ~1 px). 사진은 링크만 (복사 안 함). |
| `mvs_tiles.py` | 큰 SfM 조각을 MVS 구역으로 나눈다 (2026-11-09, 수집 전부 판). |
| `naver_mesh_check.py` | 네이버 3D 메시 (panos/<id>/model.npz, 수집 세션이 받은 것) 의 축 규약을 정하고, 복원 점과의 거리를 잰다 (독립 형상 대조). |
| `naver_mesh_world.py` | 네이버 3D 메시 → 세계 좌표 점 (면 위 고르게 뽑음). 자세는 복원 (VGGT 또는 SfM) 의 파노라마 자세를 쓴다. |
| `naver_up.py` | 15-9절: 네이버 파노라마의 '위' (+z) 와 실제 연직의 차를 네이버 3D 메시 (work/panos_all/<pano>/model.npz) 의 벽 법선으로 잰다. |
| `outline_check.py` | 맞춘 SfM 점 ↔ V-World 동 윤곽 (수평 거리) · v5 높이 대조, 그림 (형상만: 점 · 윤곽 · 카메라 자리). |
| `pano_ground_z.py` | 파노라마마다 카메라 높이 z = v5 땅 (site · ground) + 카메라 높이 (set_prior_z.py 와 같은 규칙) → json. |
| `pose_compare.py` | 두 복원의 파노라마 자세 견주기 (같은 v5 좌표에 맞춘 뒤). 사용: python pose_compare.py <A poses npz> <B poses npz> <out.json> |
| `range_ratio.py` | 같은 광선에서 복원 점 거리 ÷ 네이버 메시 거리 (축척 대조). 자세 = poses.npz 의 파노라마 자세, 메시 규약 H2. |
| `range_ratio_sfm.py` | COLMAP 점 거리 ÷ 네이버 메시 거리 (같은 광선). 그 파노라마 면이 본 점 (트랙) 만 쓴다. |
| `remap.py` | 이미 맞춘 database 로 지도 만들기만 다시 (사전값 · 설정 시험용). |
| `render_check.py` | v5 모델을 파노라마 자리에서 360° 로 광선 추적해, 사진과 같은 등장방형 띠로 만든다 (방향 규약 · 자리 점검). |
| `report/posters.py` | 찍은 화면을 대표 그림(webp)으로 줄이고, 한눈에 볼 모음도 만든다. 사용: posters.py <찍은 폴더> |
| `report/posters2.py` | 단계별 3D 의 대표 그림. 사용: posters2.py <찍은 폴더> |
| `report/prep.py` | 보고서용 3D 자료 줄이기 (내부 전용). 점: 헤더 없는 uint16 xyz(3) + uint8 rgb(3), 축척은 json 에. |
| `report/spot.py` | 한 지점 복원의 단계별 3D (내부 전용). 파노라마 틀을 정합 자세 G 의 회전으로 세워 카메라를 원점에 둔다. GLB = (동, 위, −북). |
| `report/stages.py` | 단계별 3D (내부 전용): 한 자리 메시, 맞추기 전·뒤 벽 점, 요철, 믿을 수 있는 벽, 잰 선, 조립. 좌표 GLB = (동, 위, −북). |
| `report_web/app.js` | (설명 없음) |
| `report_web/report.css` | ways{display:flex;background:var(--soft);border-radius:10px;padding:3px}#ways button{border:0;background:none;min-height:44px;padding:0 16px;border-radius:8px;color:var(--sub);white-space:nowrap}#ways button[aria-pressed=true]{background:var(--bg);color:var(--ink);font-weight:700;box-shadow:0 1px 4px #0003} |
| `reproj_check.py` | VGGT 자세의 재투영 오차: COLMAP 모델의 점 트랙 (옆면 관측) 을 VGGT 세계 자세 (views_world.npz) 로 다시 삼각측량해 2048 px 면에서 잰다. |
| `run_guarded.sh` | 명령을 nice 10 으로 돌리고 온도 감시를 붙인다. 사용: bash run_guarded.sh <기록 접두> <명령 ...> |
| `run_shared_gpu.sh` | GPU 를 ComfyUI 와 나눠 쓰는 긴 작업용 (run_guarded.sh 와 같고, 감시만 gpu_share_guard.sh). |
| `run_variants.sh` | 같은 33곳 (work/proto_ids.txt) 으로 VGGT 입력 구성 4가지를 다시 돌려 견준다. |
| `sam3_cars.py` | SAM 3 (글 프롬프트) 로 거리뷰 큐브 면의 차를 잡아 가림판을 만든다 (14절 땅 · 벽 사진 입히기에서 뺄 화소). 내부 전용. |
| `sam3_cars_tmux.sh` | 14절: SAM 3 차 가림판 (조각 0 · 1 큐브 옆면 3,357장, 약 30분). tmux 'sam3-cars' 에서 돈다. |
| `sam3_mask.py` | SAM 3 (글 프롬프트) 로 120동 마스크 → TRELLIS.2 입력 RGBA. 사용: venv-sam3/bin/python -I sam3_mask.py |
| `scene_mesh.py` | v5 장면 (meshes.npz + scene.json 물체 행렬) → 세계 좌표 삼각형 하나로 합친 npz. 원본은 읽기만 한다. |
| `set_prior_z.py` | database 의 위치 사전값 z 를 땅 높이 + 카메라 높이로 다시 쓴다 (2026-11-09). |
| `sfm_all_tmux.sh` | 수집 전부 SfM 을 tmux 안에서 끝까지 (2026-11-09, 사용자: tmux 로): 1단계 (특징 · 짝, 이어 하기) → 2단계 (지도) → 뒤 점검. |
| `sfm_allp_tmux.sh` | 수집 전부 SfM 다시 (2026-11-09): work/sfm_all 의 특징 · 짝 (database) 을 그대로 쓰고, 지도만 GPS 위치 사전값을 넣어 다시 만든다. |
| `sfm_allq_tmux.sh` | 수집 전부 SfM 세 번째 (2026-11-09 21시): work/sfm_allp 와 같은 database (사전값 z = 땅 + 2.15 m) 로, 사전값 손실만 squared 로 바꿔 지도를 다시 만든다. |
| `sfm_allr_tmux.sh` | 수집 전부 SfM 네 번째 (2026-11-09 23시 40분): 강건 손실 판 (work/sfm_allp) 큰 조각을 축척이 같은 덩어리로 나눈 뒤 (tools/split_rigid.py → work/sfm_allg), |
| `sfm_rig.py` | 네이버 거리뷰 큐브맵 → COLMAP SfM (pycolmap 4.2.1, CPU). 한 파노라마 = rig 한 틀 (면 5장, 중심 같음, 상대 회전 고정). |
| `sky_align.py` | 사진 하늘 마스크 ↔ 모델 하늘 (광선이 아무것도 안 맞음) 을 방위 보정값마다 견줘, front 면 방위 보정값을 찾는다. |
| `split_rigid.py` | 큰 SfM 조각을 축척이 같은 덩어리로 나눠 덩어리마다 따로 GPS 에 맞춘다 (2026-11-09, 12절). |
| `spot/cap_check.py` | 14절 채움 검증: 같은 Depth Pro 2 뷰 · 같은 미터 축척에서 위 · 아래 채움 DA3 만 다른 두 판 (hyb_m = s75ref, hyb_m_vo = 15-10 DA3) 을 견준다 (내부 전용). |
| `spot/convert_dinov3.py` | 9절: HF 형식 DINOv3 ViT-S/16 (facebook/dinov3-vits16-pretrain-lvd1689m, 사용자 계정 접근 허락) 을 원래 (torch hub) 키 이름으로 바꾼다. |
| `spot/da3_spot1.py` | spot_lab 사본 (tools/da3_spot.py 를 고치지 않고 복사, 2026-11-14): 한 장씩 (--chunk 1) 돌릴 때 묶음 안 뷰 짝이 없어 회전 점검이 빈 값으로 멈추던 것만 고쳤다. 경로는 runs/streetview-recon 기준이다. |
| `spot/dp2_chain.sh` | 11절: Depth Pro 2 면 깊이 (dp2_spot.py 의 views_*) 를 6절과 같은 도구로 합치고 (CPU), SXE 는 다른 사진 자리 투영 비교까지 한다. 끝나면 dp2/chain.done. |
| `spot/dp2_eval.py` | 11절 평가: Depth Pro 2 판을 6절 잣대 그대로 s75ref · s90 과 견주고, 면 모서리의 축척 차와 미터 축척을 잰다 (내부 전용). |
| `spot/dp2_rings.py` | 12절: Depth Pro 2 H+ 로 옆면 넷 묶음 + 올려본각 고리 (방위 0 · 90 · 180 · 270°) 묶음을 돌려, 열두 장짜리 da3.npz 를 만든다 (내부 전용). |
| `spot/dp2_spot.py` | 11절: Depth Pro 2 (Apple, 가중치 연구 목적 전용) 를 한 자리의 큐브 면 여섯 (2048 px, 초점 1024 px) 에 그대로 넣는다 (내부 전용). |
| `spot/fov_eval.py` | 화각 비교 실험 평가 (spot_lab 3절): 뷰마다 DA3 거리를 같은 광선의 자기 네이버 메시 거리와 견준다 (내부 전용). |
| `spot/fov_sweep.py` | 화각 비교 실험 (spot_lab 3절): 자기 네이버 메시가 있는 6곳에서, 같은 방향 12개를 화각마다 다시 그려 DA3 Nested 에 한 장씩 넣는다 (내부 전용). |
| `spot/fused_bins_check.py` | 6절 점검: within1 (25 m 밖 깊이 경계 가운데 사진 경계 1 화소 안) 을 판 자신의 거리 칸과 공통 거리 칸 (faces_s90 면 깊이) 으로 함께 센다 (내부 전용). |
| `spot/fused_chain.sh` | 6절: 7곳 (자기 메시 6곳 + SXE) 의 회전 뷰 전체를 DA3 에 한 장씩 넣고 (GPU), 면 깊이로 합친다 (CPU). 끝나면 fused/chain.done. |
| `spot/fused_eval.py` | 6절 평가: 합친 면 깊이 (tools/depth_to_faces.py 결과, 면 2048×2048 · 사진과 1:1) 를 자기 메시 (큰 모양) 와 사진 경계 (세부) 로 견준다 (내부 전용). |
| `spot/grid_report.py` | 4절 격자 정리: fov_eval.py 결과 (sweep + grid, --base ref_c4r1008) 에서 4-1 의 미리 정한 판정을 계산한다 (내부 전용). |
| `spot/hyb19_chain.sh` | 14절: 섞은 판 hyb_m (Depth Pro 2 미터, 위 · 아래는 15-10 DA3 채움) 을 SXE 둘레 19곳에 만들고, 15-10 도구로 정합 · 땅 맞춤 · 위에서 본 판까지. 끝나면 hyb19/chain.done. |
| `spot/hyb19_eval.py` | 14절 평가: 섞은 판 19곳 (hyb19) 의 정합 · 위에서 본 판을 15-10 (spot_vo, DA3 판) 과 같은 잣대로 견준다 (내부 전용). |
| `spot/hyb_calib.py` | 12절 보정: 평가에 쓰지 않는 6곳에서 Depth Pro 2 고리 뷰 (±35°) 의 '거리 ÷ 자기 메시 거리' 를 광선 올려본각 5° 칸으로 모아 전환 올려본각을 정한다 (내부 전용, CPU). |
| `spot/hyb_chain.sh` | 12절: 섞은 판 (Depth Pro 2 옆면 묶음 + ±35° 고리 묶음, 범위 밖은 DA3 s75ref) 을 7곳 합치고 SXE 투영 비교까지 한다. 끝나면 hyb/chain.done. |
| `spot/hyb_eval.py` | 12절 평가: 섞은 판 (hyb) 을 11절 잣대 그대로 s75ref · s90 · Depth Pro 2 옆면 묶음 (dp2_H_c4) 과 견준다 (내부 전용). |
| `spot/hyb_fig_register.py` | [14절 hyb_fig_register.py] tools/fig_register.py 를 고치지 않고 복사해, 남김 규칙의 '표본 ≥ 3' 만 --min-n (기본 1) 로 바꾼 것 (섞은 판 면 화소 표본 1–3). |
| `spot/hyb_register.py` | [14절 hyb_register.py] tools/spot_register.py 를 고치지 않고 복사해 고친 것 (2026-12-05). 바뀐 곳은 '# [14절]' 로 표시했다. |
| `spot/hybrid_faces.py` | [12절 hybrid_faces.py] tools/depth_to_faces.py 를 고치지 않고 복사해 고친 것 (2026-12-05). 바뀐 곳은 '# [12절]' 로 표시했다. |
| `spot/pano_quality.py` | 8절: 파노라마 면 JPEG 의 품질 값 · 색 표본화 · 가는 무늬의 세기를 잰다. 사진은 내보내지 않고 숫자만 찍는다. |
| `spot/probe_res.py` | 화각 비교 실험 전: DA3 Nested 에 뷰 한 장을 넣을 때 이 GPU (12 GB) 가 받는 가장 큰 크기를 잰다 (내부 전용). |
| `spot/render_views.py` | 한 지점 DA3 실험 (spot_lab): DA3 에 넣은 회전 뷰를 보기용 그림으로 만들고, Mac 로컬 뷰어용 정적 페이지 자료를 만든다 (내부 전용, 사진 포함). |
| `spot/scale_eval.py` | 13절 평가: 섞은 판의 절대 축척 두 가지 (hyb = 카메라 높이 2.40 m 맞춤, hyb_m = Depth Pro 2 미터 그대로) 를 독립 자료로 견준다 (내부 전용). |
| `spot/spotlib.py` | spot_lab 공용 함수: 회전 뷰 그리기 · DA3 올리기 · ComfyUI 큐 확인 (내부 전용). |
| `spot/stream_abot.py` | 9절: ABot-Recon (Amap, 가중치 CC BY-NC 4.0) 을 front 면 영상에 돌린다 (내부 전용). |
| `spot/stream_da3.py` | 9절 대조: DA3 Nested (CC BY-NC 4.0) 를 front 면 91장에 한 장씩 돌린다 (내부 전용, 영상 정보 없음). |
| `spot/stream_eval.py` | 9절 평가: 스트리밍 복원 모델의 프레임별 깊이 · 궤적을 독립 자료 (자기 네이버 메시 · GPS · 네이버 방향) 와 견준다 (내부 전용). |
| `spot/stream_frames.py` | 9절: 2026-07-16 촬영 길 (91곳, 약 5 m 간격) 의 front 면을 시간 순 '영상' 으로 묶는다 (내부 전용). |
| `spot/stream_meshpair.py` | 9절 보조 기준: 이웃 곳 (약 5 m) 의 네이버 메시끼리 ICP 로 맞춰 상대 자세 (회전 · 이동) 를 얻는다 (내부 전용, CPU). |
| `spot/stream_metrictrail.sh` | 9절: MetricTrail (ViPE pipeline=metrictrail, 국소 판 · 기본 설정) 을 front 면 영상에 돌린다 (내부 전용). |
| `spot/stream_mt_export.py` | 9절: MetricTrail (ViPE) 결과를 stream_eval.py 형식으로 옮긴다 (내부 전용). |
| `spot/zoom_chain.sh` | 7-4 가 (사용자 승인 뒤에만 돌린다): 키운 뷰 판 s45z — 45° · 1512 px (사진의 1.78배), 7곳 × 140장을 DA3 에 한 장씩 (GPU), |
| `spot/zoom_detail.py` | 7절: 화각을 줄여 사진보다 촘촘하게 그린 뷰 (디지털 줌) 가 먼 세부를 낫게 하나 — 3 · 4 · 5절의 한 장씩 결과를 사진 해상도에서 견준다 (내부 전용). |
| `spot_register.py` | 15-10절: VGGT-Ω 자세로 여러 파노라마의 DA3 면 깊이 점을 한 틀에 모으고, 정합을 잰다 (내부 전용: 사진 색 점). |
| `spot_select.py` | 15-10절: 한 파노라마 둘레 반지름 안의 파노라마 (모든 수집 묶음) 를 골라 색인 · 목록을 만든다 (내부 전용). |
| `spot_topdown.py` | 15-9절: 한 파노라마의 사진 화소 깊이 (depth_to_faces.py 출력) 로 위에서 본 정사 영상을 만든다 (내부 전용: 사진 색). |
| `spot_vo_after.sh` | 15-10절 뒤처리 (CPU): 정합 · 잣대 → 판 A 위에서 본 뷰 (파노라마별 땅 판) → 땅 맞춤 (판 G) → G 를 더해 잣대 다시 |
| `spot_vo_chunks.py` | 15-10절: 한 자리 둘레 파노라마 (여러 날짜) 를 VGGT-Ω 덩어리로 돌린다 — ffm_chunks.py 를 그대로 쓰고 덩어리 고르기만 바꾼다 (내부 전용). |
| `spot_vo_tmux.sh` | 15-10절: SXE-8TB 둘레 19곳 (15 m 안, 다섯 날짜) — SAM 3 가림판 → DA3 회전 뷰 깊이 → 면 깊이 (VGGT-Ω 자세) (내부 전용). |
| `submodel.py` | COLMAP 모델에서 영상 목록만 남긴 부분 모델 (텍스트, rig 없는 옛 형식). 사용: venv-mvs/bin/python -I submodel.py <모델> <영상 폴더> <out 폴더> |
| `summ_align.py` | align_*.json 요약 한 줄씩 + 전체 중앙값. |
| `tex_cams.py` | 사진 입힌 덩어리 (13절) 1단계: MVS 작업 폴더의 카메라를 v5 좌표로 내보낸다. |
| `tex_ground.py` | 사진 입힌 땅 (14절): 거리뷰 사진을 땅 면에 투영해 위에서 본 땅 텍스처를 만든다 → 텍스처 GLB. 내부 전용 (사진에서 나온 텍스처다). |
| `tex_massing.py` | 사진 입힌 덩어리 (13절 시범): 동 덩어리의 벽에 거리뷰 사진을 투영해 입힌다 → 텍스처 GLB. 내부 전용 (사진에서 나온 텍스처다). |
| `tex_sparse.py` | 사진 입힌 땅 (14절) 준비: MVS 작업 폴더의 희소 SfM 점을 v5 좌표로 내보낸다 (땅 높이 재기용). |
| `tex_view.py` | 사진 입힌 덩어리 점검용 작은 뷰어 (127.0.0.1 전용, 내부 확인용). 메인 뷰어 8793 을 다시 띄우지 않고 시점을 시험한다. |
| `thermal_guard.sh` | CPU 온도 기록 · 과열 멈춤: 5 초마다 x86_pkg_temp 를 적고, 90 °C 이상이면 대상 PID 를 SIGSTOP, 75 °C 아래로 식으면 SIGCONT. |
| `tower_outlines.py` | v5 동 메시를 수평으로 잘라 윤곽 선분을 얻는다 (v5 의 동 벽 = V-World dt_d198 · LT_C_SPBD 윤곽을 세운 것이라, 자른 선 = 그 윤곽 + 모델이 붙인 돌출). |
| `trellis_check.py` | TRELLIS.2 생성 메시 방향 점검 (내부 전용): 뷰어에 놓은 자리 (trellis_120.json) 와 그 자리를 세로축으로 180° 돌린 자리에서 |
| `trellis_dist.py` | TRELLIS.2 생성 메시 (뷰어 자리, trellis_120.json) 가 잰 점에서 얼마나 떨어져 있는지 (120동). 숫자만 낸다. |
| `trellis_fit.py` | TRELLIS.2 GLB (glTF: x 오른쪽 · y 위 · z 앞 = 입력 사진 쪽, 정규화 상자) → 120동 자리에 놓는 변환 (viser add_glb: 축마다 scale · wxyz · position). |
| `vggt_align.py` | VGGT 덩어리 결과 → v5 지역 좌표로 맞춤 · 점검 · 합친 점구름. |
| `vggt_chunks.py` | 네이버 거리뷰 큐브 면 → VGGT-1B 덩어리 추론 (피드포워드). 덩어리 = 이웃 파노라마 K 곳 × 면 F 장. |
| `vggt_graph.py` | VGGT 덩어리들을 한 좌표계로: 덩어리마다 닮음 변환 (축척 · 회전 · 이동) 을 GPS · 중력 · 땅 높이 · 덩어리 사이 겹침으로 함께 맞춘다. |
| `viewer.py` | 청림동 거리뷰 복원 3D 뷰어 (viser). 내부 전용 — 사진 색 점은 네이버 거리뷰 (© NAVER Corp., 비공식 경로) 에서 나왔다. |
| `viewer_prep.py` | 3D 뷰어용 자료 (내부 전용, 이 컴퓨터 안에서만 본다). 기존 결과 파일은 읽기만 하고 work/viewer/ 에 새로 쓴다. |
| `viewer_restart.sh` | 뷰어 서버 다시 띄우기: PID 파일의 프로세스를 끄고, 8793 이 비면 분리 실행, 실제 python PID 를 적는다. |
| `viewer_shot.py` | 뷰어 화면 점검 (내부 확인용, 사진 색이 들어가므로 work/viewer/ 에만 둔다). 사용: ~/apt-recon/webcheck/bin/python viewer_shot.py <url> <out 접두> |
| `viewer_shot2.py` | 시험 구역 고해상도 층 화면 점검 (내부 확인용). 사용: ~/apt-recon/webcheck/bin/python viewer_shot2.py <url> <out 접두> |
| `viewer_shot3.py` | TRELLIS.2 층 화면 점검 (내부 확인용). 사용: ~/apt-recon/webcheck/bin/python viewer_shot3.py <url> <out 접두> |
| `viewer_shot4.py` | 단지 전체 MVS 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만). 사용: ~/apt-recon/webcheck/bin/python viewer_shot4.py <url> <out 접두> |
| `viewer_shot5.py` | MapAnything 시험 묶음 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만). |
| `viewer_shot6.py` | 모델 비교 시험 묶음 화면 점검 (DA3 판) (내부 확인용, 화면 사진은 work/viewer/ 에만). |
| `viewer_shot7.py` | 모델 비교 시험 묶음 화면 점검 (VGGT-Ω 판) (내부 확인용, 화면 사진은 work/viewer/ 에만). |
| `viewer_shot8.py` | VGGT-Ω 전체 실행 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만). |
| `viewer_shot_spot.py` | 15절 DA3 한 자리 점 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만 — 사진 색 점이다). |
| `viewer_shot_tex.py` | 14절 사진 입힌 땅 · 덩어리 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만 둔다 — 사진에서 나온 텍스처가 보인다). |
| `views.py` | 큐브맵 6면 → 임의 방위 · 고개 · 화각의 원근 뷰 (쌍선형). 뷰 틀 = 파노라마 틀 (front 방위 0) 기준. |
| `views_gpu.py` | views.render 의 GPU 판 (torch grid_sample). 같은 규약 (views.view_R · cube.face_R), ss 배 크게 그린 뒤 평균으로 줄인다. |
| `vo_full_sens.sh` | VGGT-Ω 전체 실행의 점 고르기 시험 (내부 전용): 그래프 맞춤은 그대로, 깊이 신뢰도 분위만 바꿔 합친 점구름을 다시 뽑고 |
| `vo_full_summary.py` | VGGT 전체 실행 (4–9절) 과 VGGT-Ω 전체 실행 (vo_full_tmux.sh) 을 같은 수치로 한 표에 모은다 (내부 전용). |
| `vo_full_tmux.sh` | VGGT-Ω 전체 실행: 4–9절의 VGGT 전체 실행을 VGGT-Ω 로 다시 (내부 전용). |
| `vworld_outlines.py` | v5 빌더와 같은 규칙으로 V-World 동 윤곽을 캐시 파일에서 읽는다 (네트워크 안 씀, 원본 읽기만). |
| `wall_table.py` | 벽마다 세 근거의 입면 자리 (V-World 윤곽 기준) 를 한 표로. 사용: python wall_table.py <vggt.json> <colmap.json> <mesh.json> <out.csv> |
<!-- tools-table:end -->

## 실행 환경

- 파이썬 가상환경은 저장소에 없다. 도구가 가져오는 외부 모듈: `numpy` · `scipy` · `PIL` · `matplotlib` · `open3d` · `pycolmap` · `torch` · `vggt` · `trimesh` · `viser` · `playwright` (`tools/colab/` 은 `trellis2` · `o_voxel` · `safetensors` 도). 버전은 고정하지 않았다.
- GPU 를 쓰는 도구(`vggt_chunks.py` 등)는 시작 전에 로컬 ComfyUI 큐(127.0.0.1:8189)가 비었는지 본다. 다른 환경에서는 이 검사를 바꿔야 한다.
- 입력 사진 · 파노라마 목록은 따로 준비해야 한다. 도구마다 머리말에 입력 형식이 적혀 있다.
- 일부 도구(`after_sfm.sh` · `run_variants.sh` · `viewer_prep.py` 등)는 작업 환경의 경로(`~/lightlab/runs/...` · `~/apt-recon/venv`)를 그대로 쓴다. 다른 환경에서는 경로를 바꿔야 한다.

## 알려진 점 (2026-11-07 시험 기준, 재검증 전)

- 큐브맵 6면을 그대로 넣으면 한 파노라마의 면들이 수 m 흩어진다. 큐브맵에서 겹치는 원근 뷰 8–12장을 다시 그려 넣으면 GPS 와의 차가 2.6 m 에서 0.9 m 로 줄었다.
- 덩어리는 이웃 4–5곳(약 30 m)이 좋았고, 64장으로 키우면 나빠졌다.
- COLMAP global mapper 는 등록 비율이 100 % 여도 GPS 와 25 m 어긋난 틀린 모델을 낼 수 있다. 등록 비율만 믿지 말고 늘 GPS 와 견준다.
- 높이는 거리 사진으로 재지 못했다(대장 높이보다 4–19 m 낮게 나옴).
