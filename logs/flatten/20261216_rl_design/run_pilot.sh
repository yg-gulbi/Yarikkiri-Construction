set -e
python3 gen.py val.npz 140 1.5 5 30 14 3
python3 gen.py tr1.npz 3360 1.5 5 30 14 4
python3 pilot.py tr1.npz 8 val.npz 24
