# UIFlow2 source micropython/docs/library/esp32.rst:582–613
from esp32 import NVS
store = NVS("uiflow_matrix")
store.set_i32("sentinel", 1729)
store.commit()
assert NVS("uiflow_matrix").get_i32("sentinel") == 1729
print("MATRIX_PASS")
