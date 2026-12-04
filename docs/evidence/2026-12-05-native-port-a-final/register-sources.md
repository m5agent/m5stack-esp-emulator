# CoreS3 native Port A register sources

UIFlow2 source is the [v2.5.5 Unit driver tree](https://github.com/m5stack/uiflow-micropython/tree/97baf1c557068ced639f902f187b5c79b6df7118/m5stack/libs/unit).

| Unit | Cross-check and resulting behavior |
| --- | --- |
| Encoder Motor Driver | UIFlow2, the U232 protocol and Arduino agree on I2C address 0x2F, signed 8-bit PWM and speed, signed LE32 encoder and target counts, float32 LE current and LE16 voltage. The protocol specifies nSleep 0 for sleep and 1 for run. Encoder direction changes reset volatile motor registers. [U232 protocol](https://docs.m5stack.com/en/protocol/U232/I2C) · [Arduino](https://github.com/m5stack/M5Unit-EncoderMotor-Driver) |
| Encoder4 Motor Driver | UIFlow2, U233 protocol and Arduino agree on I2C address 0x24, four PWM and encoder channels, 0x10-strided control banks, and a shared current and voltage reading. The U233 protocol defines no single-channel nSleep register. [U233 protocol](https://docs.m5stack.com/en/protocol/U233/I2C) · [Arduino](https://github.com/m5stack/M5Unit-EncoderMotor-Driver) |
| DigiClock | Sources agree on default 0x30, raw segments, ASCII and string banks, 0–8 brightness and firmware register 0xFE. The protocol and Arduino raw API define five segment bytes with a colon in slot 2. UIFlow2 clear sends a sixth zero, which the model accepts as padding. The physical address is selected by DIP switches. This fixture uses their default position. [Register and glyph tables](https://docs.m5stack.com/en/unit/Unit_DigiClock#protocol) · [Arduino](https://github.com/m5stack/M5Unit-DigiClock) |
| Original KMeter | Product protocol, UIFlow2 and Arduino agree on 0x66 and big-endian thermocouple and internal temperatures. The Arduino startup path also reads ID 0x3185. UIFlow2 and Arduino write the address and its complement at 0x08, along with the same sleep timer and trigger commands. The stock UIFlow2 temperature call fails on a private class constant lookup before it issues the I2C read. The raw guest probe covers the register path. [Protocol](https://docs.m5stack.com/en/unit/kmeter#protocol) · [Arduino](https://github.com/m5stack/M5Unit-KMeter) |
| Mini BPS v1.1 | The product page and address index list 0x56, as does the Arduino driver's high-address default. The schematic grounds SDO, which selects 0x70 in the QMP6988 datasheet. Product-specific Arduino examples explicitly select the low address, and UIFlow2 detects QMP6988 at 0x70. The UIFlow2 constructor's nominal 0x76 argument is for the BMP280 variant. Its implementation chooses from the first scan result. [Product and datasheet](https://docs.m5stack.com/en/unit/BPS%28QMP6988%29) · [Arduino examples](https://github.com/m5stack/M5Unit-ENV/tree/master/examples/Unit_BPS1.1_M5Core) |

The models cover I2C transactions and fixture readback. Motor motion, closed-loop
response, display optics, KMeter low-power timing, pressure sensor physics and
physical hardware remain outside this validation.
