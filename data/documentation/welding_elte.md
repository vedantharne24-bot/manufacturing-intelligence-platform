# Robotic GMAW welding digital twin process logs

- Process: welding
- Category: A (real measured data)
- Source: https://zenodo.org/records/24541940
- Publisher: ELTE Faculty of Informatics, Savaria Institute of Technology, via Zenodo
- Licence: CC BY 4.0

150 robotic MAG welds (5 travel speeds x 30 synergic steps) logged with torch signal, pose, voltage, current and wire feed.

## Files (raw, never modified)
- `w.zip` 231,146,108 bytes, sha256 `0571d738492f8a72...`

## Preprocessing
- Arc-on time = elapsed controller time between the first and last TorchSignal = 1 samples.
- Weld path length integrated from logged X/Y/Z while the arc was on.
- Used only the measured process logs; the archive's class D (synthetic) files were not read.

## Known limitations
- One robot cell, one joint type.
- Logged voltage and current follow the synergic set-points, so they cannot serve as independent power measurements.

## Modelling table `welding_arc_time`: 150 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| travel_speed_cm_min | Travel speed (cm/min) | 0 | 5 | 30.0 | 70.0 |
| path_mm | Weld path length (mm) | 0 | 150 | 192.4747 | 298.6263 |
| wire_feed_m_min | Wire feed speed (m/min) | 0 | 30 | 1.2 | 7.0 |
| arc_time_s | TARGET: Arc-on time (s) | 0 | 150 | 12.509 | 27.383 |