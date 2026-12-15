"""가상 검증: 평탄화 노드를 RViz 그리퍼 연결만 얹어서 실행 (git 에 올리지 않음)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_contact
fake_contact.install_gripper_only()
from paving_scraper.scraper_node import main
main()
