# Milling tests in two machining centres: energy consumption

- Process: milling
- Category: A (real measured data)
- Source: https://zenodo.org/records/14445879
- Publisher: Advanced Manufacturing Centre for Aeronautics (CFAA), via Zenodo
- Licence: CC BY 4.0

Controller records from an Ibarmia THR-16 machining centre: axis loads, Z power, spindle speed and spindle drive power.

## Files (raw, never modified)
- `IBARMIA_dataset.csv` 649,455 bytes, sha256 `6a6b904eec4fa768...`

## Preprocessing
- Used the Ibarmia file. The GMTK file was set aside: its spindle-speed channel stays near 0 rpm, so it describes a different axis.
- Removed exact duplicate rows.
- Removed the power_consumption class, which is derived from the target (leakage).

## Known limitations
- Rows are shuffled and carry no timestamp or tool/part identifier. Only 156 of 5,199 unique rows hold native 32-bit sensor values; the rest appear resampled or augmented by the publisher. The split keeps feature-space clusters together, but leakage cannot be ruled out. An earlier random split scored test R2 0.926; the cluster split scores far lower, which shows how much that score owed to near-duplicate rows.
- Inputs are live controller signals: useful for monitoring, not for quoting before the cut.

## Modelling table `milling_spindle_power`: 5199 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| spindle_rpm | Spindle speed (rpm) | 0 | 4293 | 7.8538 | 5000.6104 |
| load_x_pct | X axis load (%) | 0 | 4055 | -0.1481 | 44.1436 |
| load_z_pct | Z axis load (%) | 0 | 4727 | -0.0735 | 33.4229 |
| power_z_w | Z axis power (W) | 0 | 3991 | -1992.4478 | 9171.2627 |
| spindle_override_pct | Spindle override (%) | 0 | 3660 | 50.0 | 110.112 |
| spindle_drive_kw | TARGET: Spindle drive power (kW) | 0 | 5189 | -0.1057 | 19.2491 |