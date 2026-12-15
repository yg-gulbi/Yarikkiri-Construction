# 20261215_204614_s05_roll — 롤러 굴리기 1회

인자 (20261215_204539_scr_flatten/run.json): "roll_args": "-p mode:=roll -p x_end:=395.0 -p repeat:=1 -p force_n:=2.0 -p floor_z:=6.2 -p stop_n:=1.5 -p n_stop:=30 -p force_mode:=rel -p sink_mm:=6.0 -p lift_mm:=6.0"

| 닿은 z | 멈춘 이유 | ΔFz 평균 (σ) N | z 범위 |
|---|---|---|---|
| 13.89 | done | 1.60 (0.60) | 11.98~15.14 |

출처: events.log "[roll] 줄 1 회 1" 줄.

## 해석
- 거짓 닿음 없이 완료. 닿은 z 13.89 는 20:07~20:41 4회(13.53~13.98) 범위 안 → 판 높이 재현.
- ΔFz 평균 1.60 N (20:07~20:41 의 force_n 3.0 실행은 2.30~2.59 N). 이번 force_n 2.0 → 목표 대비 0.4 N 낮음 (3.0 실행도 0.4~0.7 N 낮았음, 같은 경향).
