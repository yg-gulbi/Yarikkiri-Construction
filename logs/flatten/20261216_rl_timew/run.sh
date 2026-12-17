# 사용: run.sh 시간계수  (예: 0.002). 예시 만들기 → 모방 8분 → PPO 24분. 로봇 없음
set -e; cd "$(dirname "$0")"; W=$1; export OMP_NUM_THREADS=
unset OMP_NUM_THREADS
echo "start $(date -Is) 시간 계수 $W"
sed -i "s/\.0005f/${W}f/g" ls.c; sed -i "s/\.0005\*/${W}*/g" rl.py scen100.py
grep -c "${W}f" ls.c; grep -c "${W}\*" rl.py
gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC ls.c -o ls.so -lm
python3 gen.py val.npz 140 1.5 5 30 14 3
python3 gen.py tr1.npz 3360 1.5 5 30 14 4
python3 pilot.py tr1.npz 8 val.npz 24
echo "end $(date -Is)"
