# Native DoF Unit probe

Use stock UIFlow2 v2.5.5 on CoreS3 with an isolated Device Service. Attach
PaHub on Port A, then attach DoF6, DoF9 and DoF10 on channels 0, 1 and 2.
Set each fixture to 0.25 g on X, 1 g on Z, 10 degrees per second on Y and
29.5 °C, with 100250 Pa on DoF10. Run the matrix driver with
`--probe-timeout 45` to allow all three configuration uploads to complete.

The probe checks both BMI270 strap addresses, the BMM350 and SPL06
addresses where applicable, and stock-driver readbacks. The SPL06 model
uses synthetic coefficients and a fixed pressure fixture.

[Bounded evidence](../../../docs/evidence/2026-12-04-native-dof/summary.json)
