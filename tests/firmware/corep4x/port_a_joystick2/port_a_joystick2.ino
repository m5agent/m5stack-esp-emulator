#include <Wire.h>

constexpr uint8_t kJoystickAddress = 0x63;

bool readRegisters(uint8_t reg, uint8_t *data, size_t size) {
  Wire.beginTransmission(kJoystickAddress);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(kJoystickAddress, size) != size) {
    return false;
  }
  for (size_t i = 0; i < size; ++i) {
    data[i] = Wire.read();
  }
  return true;
}

void setup() {
  Serial0.begin(115200);
  if (!Wire.begin(18, 16, 100000)) {
    Serial0.println("COREP4X_PORT_A_I2C_INIT_FAILED");
    return;
  }

  Wire.beginTransmission(kJoystickAddress);
  const auto status = Wire.endTransmission();
  if (status != 0) {
    Serial0.printf("COREP4X_PORT_A_NO_ACK status=%u\n", status);
    return;
  }

  uint8_t axes[4], button;
  if (!readRegisters(0x50, axes, sizeof(axes)) || !readRegisters(0x20, &button, 1)) {
    Serial0.println("COREP4X_PORT_A_READ_FAILED");
    return;
  }
  const int16_t x = axes[0] | (axes[1] << 8);
  const int16_t y = axes[2] | (axes[3] << 8);
  Serial0.printf("COREP4X_PORT_A_JOYSTICK2 x=%d y=%d button=%u\n", x, y, button);
}

void loop() {
  delay(1000);
}
