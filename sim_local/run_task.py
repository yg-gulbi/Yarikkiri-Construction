"""가상 검증: jhk 작업 노드 (block_place_stock) 를 가상 접촉으로 실행 (git 에 올리지 않음)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_contact
fake_contact.install(placed=0)
from rokey.block_place_stock import main
main()
