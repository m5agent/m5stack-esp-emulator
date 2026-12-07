# UIFlow2 coder docs/hardware/imu.md:76 and :80
import M5
M5.begin()
M5.update()
accel = M5.Imu.getAccel()
gyro = M5.Imu.getGyro()
assert len(accel) == 3 and len(gyro) == 3
print("IMU_SAMPLE", accel, gyro)
print("MATRIX_PASS")
