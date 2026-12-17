# block_place_hmi.launch.py
# 제어 HMI(paving_hmi) + 적재대 잡기/놓기 작업 노드(block_place_stock) + 관제 웹 대시보드
# + ② 평탄화 노드(paving_scraper scraper_node) + ② 다짐판 노드(paving_inspect tamp_flat) + ④ 단차 검사 노드(paving_inspect inspect_node) + DB 기록을 한 번에 띄운다.
# 공정: ① 적재대 확인 → ② 평탄화(평탄화 노드에 요청) → ③ 블록 설치 → ④ 단차 검사(검사 노드에 요청)
#   ② 끝 다지기는 다짐판 두드리기, ④ 는 롤러를 집어 3줄을 한 번씩 굴려 잼 (12-16). 스크래퍼·다짐판·롤러가 모두 받침에 꽂혀 있어야 함
# 작업 노드는 wait_hmi:=true 로 떠서, HMI 에서 [시작]을 눌러야 로봇이 움직인다.
#
# 준비 (한 번만): paving_hmi 는 ws_cobot1 워크스페이스에 있으므로 빌드해서 같이 source 해야 한다
#   cd ~/ws_cobot_pjt/c-1/ws_cobot1 && colcon build --packages-select paving_hmi
#
# 실행
#   source ~/ws_cobot_pjt/c-1/ws_dsr/install/setup.bash
#   source ~/ws_cobot_pjt/c-1/ws_cobot1/install/setup.bash
#   ros2 launch rokey block_place_hmi.launch.py                       # bringup 은 따로 켜 둔 상태
#   ros2 launch rokey block_place_hmi.launch.py bringup:=true         # bringup(real)까지 같이
#   ros2 launch rokey block_place_hmi.launch.py grip_depth:=30.0      # 잡는 깊이 바꿔서
#   ros2 launch rokey block_place_hmi.launch.py area:=lower           # 아래쪽 인도 (놓는 위치 Y -272.71mm)
#   ros2 launch rokey block_place_hmi.launch.py web:=false            # 웹 대시보드 없이
# 어느 폴더에서 실행해도 됨 (위 두 setup.bash 를 source 한 터미널이면 됨)
#
# 인자
#   bringup     : true 면 m0609_rg2_bringup 을 real 로 같이 띄움 (기본 false)
#   host        : 로봇 IP (기본 192.168.1.100)
#   delay       : bringup 을 같이 띄울 때 작업 노드를 몇 초 뒤에 띄울지 (기본 15)
#   grip_depth  : 잡는 깊이 [mm] (기본: block_place_stock.py 의 GRIP_DEPTH)
#   area        : 설치 구역 기본값 upper / lower / both (기본 upper. HMI [계획 적용]의 설치 구역이 우선)
#                 lower = 놓는 위치 전체 Y -272.71mm. 평탄화·단차 검사도 고른 인도에서 함
#   web         : 관제 웹 대시보드(backend/app/main.py)도 띄울지 (기본 true)
#   web_port    : 웹 포트 (기본 8000) -> 같은 Wi-Fi 에서 http://<노트북 IP>:8000
#   repo        : 저장소(c-1) 경로. 비우면 이 패키지 설치 위치에서 찾음 (ws_dsr/install/rokey/share/rokey 에서 5단계 위)
#   flat        : ② 평탄화를 할지 (기본 true, false 면 평탄화·다짐판 노드를 안 띄우고 ② 를 건너뜀)
#   tamp_only   : true 면 [시작]을 눌렀을 때 다지기만 함 (긁기·검사 노드는 안 띄움. 기본 false)
#   row4_only   : true 면 1~3줄은 이미 놓인 것으로 보고 적재대 측정 뒤 4줄만 놓음 (평탄화·다지기·검사 안 함. 기본 false)
#   inspect     : ④ 단차 검사를 할지 (기본 true, false 면 검사 노드를 안 띄우고 ④ 를 건너뜀)
#   db          : DB 기록 노드(paving_db_logger)도 띄울지 (기본 true)

import os

from ament_index_python.packages import get_package_share_directory, PackageNotFoundError
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, LogInfo,
                            OpaqueFunction, Shutdown, TimerAction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def setup(context):
    def arg(name):
        return LaunchConfiguration(name).perform(context)

    try:
        get_package_share_directory("paving_hmi")
    except PackageNotFoundError:
        raise RuntimeError(
            "paving_hmi 패키지를 찾지 못함. 한 번 빌드하고 source 하세요:\n"
            "  cd ~/ws_cobot_pjt/c-1/ws_cobot1 && colcon build --packages-select paving_hmi\n"
            "  source ~/ws_cobot_pjt/c-1/ws_cobot1/install/setup.bash")

    # 2026-12-14 (chan): HMI 가 끝나면(창 닫기) 이 launch 로 띄운 노드를 모두 끈다 (bringup:=true 면 bringup 도).
    #   HMI 는 닫을 때 확인을 받고, 작업 중이면 작업 정지·두산 급정지를 먼저 보낸다.
    actions = [Node(package="paving_hmi", executable="paving_hmi", output="screen",
                    on_exit=Shutdown(reason="HMI 종료 → 모든 노드 종료"))]

    if arg("web").lower() == "true":
        repo = arg("repo") or os.path.normpath(os.path.join(get_package_share_directory("rokey"), *[".."] * 5))
        web_main = os.path.join(repo, "backend", "app", "main.py")
        if not os.path.isfile(web_main):
            raise RuntimeError(f"웹 대시보드 파일이 없음: {web_main}\n"
                               f"  repo:=<c-1 저장소 경로> 로 알려 주거나 web:=false 로 끄세요")
        actions.append(ExecuteProcess(cmd=["python3", web_main, "--ros-args", "-p", f"port:={arg('web_port')}"],
                                      name="paving_web", output="screen"))
        actions.append(LogInfo(msg=f"관제 웹: http://<노트북 IP>:{arg('web_port')} (읽기 전용)"))

    if arg("db").lower() == "true":
        actions.append(Node(package="paving_hmi", executable="paving_db_logger", output="screen"))

    robot_nodes = []                                  # 로봇을 움직이는 노드 (bringup 뒤에 띄움)
    tamp_only = arg("tamp_only").lower() == "true"
    row4_only = arg("row4_only").lower() == "true" and not tamp_only
    flat = arg("flat").lower() == "true" and not row4_only
    inspect = arg("inspect").lower() == "true" and not row4_only
    if flat or tamp_only:
        if not tamp_only:
            robot_nodes.append(Node(package="paving_scraper", executable="scraper_node", output="screen"))
        # 2026-12-16: ② 쓸기 뒤 다지기. 요청 대기로 띄움 (없으면 ② 끝에서 TAMP_LINK 알람). 따로 또 켜면 요청을 둘이 받으니 금지
        robot_nodes.append(Node(package="paving_inspect", executable="tamp_flat", output="screen",
                                parameters=[{"wait_request": True}]))
    if inspect and not tamp_only:
        # 2026-12-16: 재는 방법은 롤러 (paving_inspect config/inspect.yaml measure.method). 롤러가 받침에 꽂혀 있어야 함
        robot_nodes.append(Node(package="paving_inspect", executable="inspect_node", output="screen",
                                parameters=[{"method": "roller"}]))

    # flat/inspect 를 작업 노드에도 넘김: false 면 그 단계를 건너뜀 (안 넘기면 노드가 없어서 거기서 멈춤)
    params = {"wait_hmi": True, "tamp_only": tamp_only, "row4_only": row4_only,
              "flat": flat,
              "inspect": inspect,
              "drop_test": arg("drop_test").lower() == "true",
              "tilt_test": arg("tilt_test").lower() == "true",
              "press_drag": arg("press_drag").lower() == "true"}
    if arg("grip_depth"):
        params["grip_depth"] = float(arg("grip_depth"))
    params["area"] = arg("area")
    if arg("debug_task").lower() == "true":
        # 12-14: 작업 노드가 시작 2~3 s 만에 세그폴트 (C++ 쪽, 파이썬 기록 없음) -> gdb 로 띄워서 죽은 위치를 남김
        #        출력은 화면과 이 실행의 로그 폴더(~/.ros/log/<날짜>/block_place_stock-*-stdout.log) 둘 다
        task = Node(package="rokey", executable="block_place_stock", output="both", parameters=[params],
                    prefix="gdb -q -batch -ex run -ex 'info threads' -ex 'thread apply all bt 25' --args /usr/bin/python3")   # 실행 파일이 파이썬 스크립트라 python3 로 감쌈
    else:
        task = Node(package="rokey", executable="block_place_stock", output="screen", parameters=[params])

    if arg("bringup").lower() == "true":
        bringup_launch = get_package_share_directory("m0609_rg2_bringup") + "/launch/bringup.launch.py"
        actions.append(IncludeLaunchDescription(
            PythonLaunchDescriptionSource(bringup_launch),
            launch_arguments={"mode": "real", "host": arg("host")}.items()))
        delay = float(arg("delay"))
        actions.append(LogInfo(msg=f"bringup 을 띄우고 {delay:.0f}초 뒤에 작업 노드를 띄웁니다"))
        actions.append(TimerAction(period=delay, actions=[task] + robot_nodes))   # 로봇 서비스가 뜬 뒤에
    else:
        actions += [task] + robot_nodes
    actions.append(LogInfo(msg="HMI 에서 [시작]을 누르면 작업을 시작합니다"))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("bringup", default_value="false", description="bringup(real)도 같이 띄울지"),
        DeclareLaunchArgument("host", default_value="192.168.1.100", description="로봇 IP"),
        DeclareLaunchArgument("delay", default_value="15", description="bringup 뒤 작업 노드 시작 지연 [s]"),
        DeclareLaunchArgument("grip_depth", default_value="", description="잡는 깊이 [mm], 비우면 코드 기본값"),
        DeclareLaunchArgument("area", default_value="upper", description="설치 구역 기본값 upper/lower/both (HMI 계획이 우선)"),
        DeclareLaunchArgument("web", default_value="true", description="관제 웹 대시보드도 띄울지"),
        DeclareLaunchArgument("web_port", default_value="8000", description="관제 웹 포트"),
        DeclareLaunchArgument("repo", default_value="", description="c-1 저장소 경로 (비우면 자동)"),
        DeclareLaunchArgument("flat", default_value="true", description="평탄화 노드도 띄울지"),
        DeclareLaunchArgument("tilt_test", default_value="true", description="1~3줄을 벽 쪽 앞을 들어 기울여 놓기"),
        DeclareLaunchArgument("press_drag", default_value="false", description="1~3줄 블록 뒤쪽 끝을 누른 채 -X 로 끌기"),
        DeclareLaunchArgument("drop_test", default_value="false", description="1줄 1번만 얕게 잡아 벽 앞에 떨어뜨리기 (시험)"),
        DeclareLaunchArgument("tamp_only", default_value="false", description="[시작]을 누르면 다지기만"),
        DeclareLaunchArgument("row4_only", default_value="false", description="4줄만 놓기"),
        DeclareLaunchArgument("inspect", default_value="true", description="단차 검사 노드도 띄울지"),
        DeclareLaunchArgument("db", default_value="true", description="DB 기록 노드도 띄울지"),
        DeclareLaunchArgument("debug_task", default_value="false", description="작업 노드를 gdb 로 띄울지 (죽는 위치 찾기)"),
        OpaqueFunction(function=setup),
    ])
