"""가상 검증: ycs 단차 검사 노드를 가상 접촉으로 실행. 검사할 때는 12칸이 모두 놓여 있다고 봄 (git 에 올리지 않음)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_contact
fake_contact.install(placed=12)
from paving_inspect.inspect_node import main
main()
