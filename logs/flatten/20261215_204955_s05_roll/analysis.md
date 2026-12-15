# 20261215_204955_s05_roll — 롤러 굴리기 1회

인자 (20261215_204921_scr_flatten/run.json): roller_start_x 570, `mode:=roll x_end:=395 repeat:=1 force_n:=2.0 floor_z:=6.2 stop_n:=1.5 n_stop:=30 force_mode:=rel sink_mm:=6.0 lift_mm:=6.0`

| 닿은 z | 멈춘 이유 | ΔFz 평균 (σ) N | z 범위 |
|---|---|---|---|
| 13.65 | done | 1.54 (0.57) | 11.75~14.84 |

출처: events.log "[roll] 줄 1 회 1" 줄. 반납 완료 (scr events.log "반납 True").

## 해석
- 거짓 닿음 없이 완료. 닿은 z 13.65 → 오늘 x570 실행 6회 범위 13.53~13.98 안.
- force_n 2.0 두 번째 실행: ΔFz 1.54 N (20:45 실행 1.60 N) → 목표보다 약 0.45 N 낮음, 재현됨.
