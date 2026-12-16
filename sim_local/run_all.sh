#!/bin/bash
# 가상 통합 검증 (git 에 올리지 않음). 도메인 77, 이 PC 안에서만 통신.
# 띄우는 것: 에뮬레이터 bringup, TCP 등록, HMI, 웹(8000), 작업 노드(가상 접촉), 평탄화 노드(빠르게), 검사 노드(가상 접촉),
#            RViz 가상 작업장. 끄기: ./stop_all.sh
# 사용: ./run_all.sh            (스크래퍼 긁기 30 mm/s)
#       STROKE=3 ./run_all.sh   (실물 속도)
cd "$(dirname "$0")"
D=$(pwd); L=$D/logs; mkdir -p $L; : > $L/pids
source /opt/ros/jazzy/setup.bash
source ~/ws_cobot_pjt/c-1/ws_dsr/install/setup.bash
source ~/ws_cobot_pjt/c-1/ws_cobot1/install/setup.bash
export ROS_DOMAIN_ID=77 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
unset ROS_DISCOVERY_SERVER ROS_SUPER_CLIENT
export DISPLAY=${DISPLAY:-:1}
# 프로세스 그룹으로 띄워서 stop_all.sh 가 ros2 run 안쪽 파이썬까지 같이 끄게 한다
bg() { local name=$1; shift; setsid "$@" > $L/$name.log 2>&1 & echo "$! $name" >> $L/pids; }

echo "[1/4] 에뮬레이터 bringup"
DISPLAY= bg bringup ros2 launch m0609_rg2_bringup bringup.launch.py mode:=virtual host:=127.0.0.1 port:=12345 model:=m0609
for i in $(seq 1 60); do grep -q "activated" $L/bringup.log && break; sleep 2; done
grep -q "activated" $L/bringup.log || { echo "bringup 실패: $L/bringup.log"; exit 1; }
sleep 3
P=/dsr01/dsr_controller2
echo "[2/4] 홈 자세 + TCP GripperDA_v1(플랜지 + 281 mm, 12-15 jhk 실측) · Tool Weight 등록"
ros2 service call $P/motion/move_joint dsr_msgs2/srv/MoveJoint "{pos: [0.0,0.0,90.0,0.0,90.0,${J6_START:-0.0}], vel: 30.0, acc: 30.0}" > /dev/null
ros2 service call $P/system/set_robot_mode dsr_msgs2/srv/SetRobotMode "{robot_mode: 0}" > /dev/null
ros2 service call $P/tcp/config_create_tcp dsr_msgs2/srv/ConfigCreateTcp "{name: GripperDA_v1, pos: [0,0,281,0,0,0]}" | grep -o "success=[A-Za-z]*"
ros2 service call $P/tool/config_create_tool dsr_msgs2/srv/ConfigCreateTool "{name: 'Tool Weight', weight: 1.0, cog: [0,0,80], inertia: [0,0,0,0,0,0]}" | grep -o "success=[A-Za-z]*"
ros2 service call $P/tcp/set_current_tcp dsr_msgs2/srv/SetCurrentTcp "{name: GripperDA_v1}" | grep -o "success=[A-Za-z]*"
ros2 service call $P/system/set_robot_mode dsr_msgs2/srv/SetRobotMode "{robot_mode: 1}" > /dev/null

echo "[3/4] RViz 가상 작업장, HMI, 웹"
bg rviz_world python3 $D/rviz_world.py
bg rviz rviz2 -d $D/paving.rviz
bg hmi python3 $D/run_hmi.py   # 안전 감시 끈 HMI (가상 전용)
bg web python3 ~/ws_cobot_pjt/c-1/backend/app/main.py --ros-args -p port:=8000 -p host:=127.0.0.1
bg db ros2 run paving_hmi paving_db_logger --ros-args -p db_path:=$L/sim_paving.db   # 기록 (가상용 DB, 실물 DB와 분리)

echo "[4/4] 작업 노드(가상 접촉), 평탄화 노드, 검사 노드(가상 접촉)"
bg task python3 $D/run_task.py --ros-args -p wait_hmi:=true
sleep 4                                   # 작업 노드가 시작 자세를 읽은 뒤
bg flat python3 $D/run_flat.py --ros-args -p stroke_vel:=${STROKE:-30.0}
bg inspect python3 $D/run_inspect.py
sleep 8                                   # 12-16: 검사 노드와 같이 켜면 set_tool 에서 멈춤 → 늦게
bg tamp python3 $D/run_tamp.py           # 12-16 다짐판 노드 (요청 대기, 가상 접촉)
echo "다 띄움. HMI 에서 [시작]. 로그: $L/*.log, 웹: http://127.0.0.1:8000, 끄기: $D/stop_all.sh"
