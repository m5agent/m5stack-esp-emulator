# UIFlow2 coder docs/system/time.md:86 (localtime)
import time
before = time.localtime()
time.sleep_ms(1200)
after = time.localtime()
assert len(before) == len(after) == 8
assert time.mktime(after) > time.mktime(before)
print("MATRIX_PASS")
