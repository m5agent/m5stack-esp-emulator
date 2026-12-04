# Final CoreS3 Port A I2C cases

Run each Unit in its own Device Service session with the stock CoreS3 UIFlow2
v2.5.5 firmware. Provision the runtime at the commit in
[scripts/esp32sim-runtime.lock.json](../../../scripts/esp32sim-runtime.lock.json).
The probe uses CoreS3 Port A (SDA GPIO2, SCL GPIO1) through
`machine.I2C(1)`.

Use the [Device Service probe recipe](../native_port_a/README.md) with
`tests/uiflow2/native_port_a_final/main.py`. The probe config is
`{"unit": "<unit-id>"}`. Attach that Unit to `port-a` with an empty initial
fixture for every case except `kmeter`, which uses
`{"thermocouple-c": -12.25, "internal-c": 23.5}`.

The motor cases check signed encoder writes and address migration. DigiClock
checks segment readback after a string write and reads firmware version.
Mini BPS checks compensated pressure and temperature. KMeter records the
stock driver's private constant lookup error, then checks the original KMeter
register protocol through the same guest I2C controller. The evidence ZIP is
requested before stopping each session with `purge=0`.
