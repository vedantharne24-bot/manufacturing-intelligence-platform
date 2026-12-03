# Condition monitoring of hydraulic systems

- Process: hydraulic_pressing
- Category: A (real measured data)
- Source: https://archive.ics.uci.edu/dataset/447/condition+monitoring+of+hydraulic+systems
- Publisher: ZeMA gGmbH, via UCI Machine Learning Repository
- Licence: CC BY 4.0

2205 sixty-second load cycles of a hydraulic test rig with measured motor power, pressure, flow and temperature.

## Files (raw, never modified)
- `h.zip` 76,601,704 bytes, sha256 `24128aad2ee45eea...`

## Preprocessing
- Reduced each cycle to its mean pressure, flow, temperature and vibration.
- Target = mean motor power of the cycle.
- Grouped splits by component-condition combination, so a condition seen in test was never seen in training.

## Known limitations
- A hydraulic power unit, not a forming press: used as a proxy for drive power only.

## Modelling table `hydraulic_motor_power`: 2205 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| pressure1_bar | Pressure PS1 (bar) | 0 | 2205 | 155.3915 | 180.9227 |
| pressure2_bar | Pressure PS2 (bar) | 0 | 2205 | 104.4063 | 131.5891 |
| pressure3_bar | Pressure PS3 (bar) | 0 | 2205 | 0.8403 | 2.0234 |
| flow1_l_min | Flow FS1 (l/min) | 0 | 2203 | 2.0186 | 6.7227 |
| oil_temp_c | Oil temperature (C) | 0 | 2202 | 35.3138 | 57.8993 |
| vibration_mm_s | Vibration (mm/s) | 0 | 2123 | 0.5244 | 0.8391 |
| motor_power_w | TARGET: Mean hydraulic motor power (W) | 0 | 2205 | 2361.7473 | 2740.641 |