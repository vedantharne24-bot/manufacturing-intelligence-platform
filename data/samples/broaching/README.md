# Broaching: sample data for the Train a Model page

**Synthetic test data, not measurements.** `make_broaching_dataset.py` generates it from textbook broaching relations (Kienzle cutting force with hardness correction, teeth in cut from pitch, broach length from stock and rise per tooth, stroke and return times) with random scatter, setup-to-setup variation and tool wear. Use it to try the feature, never for real quoting.

Process: pull broaching on hydraulic machines: internal round holes, internal splines, keyways and external surfaces. 900 parts from 90 broach setups (10 parts each). One setup is one machine, broach, material, tool material and coolant. Settings that would exceed a machine's pull capacity were not generated, as they would not be run.

| File | Contents |
|---|---|
| `broaching_trials.csv` | All 25 columns |
| `broaching_trials.xlsx` | Same data, sheet `Trials`, plus an `About` sheet |
| `broaching_trials.pdf` | 13 columns over several pages, to test PDF reading |

## How to test

1. Open **Train a Model** and upload one of the files.
2. Process: **New process…**, name it `Broaching`.
3. Column to predict: **Cycle time (s)**. "This column measures" becomes *Processing time per part*, unit s, automatically.
4. Group column: `Setup`.
5. Inputs: Machine, Broach type, Material, Hardness, Tool material, Coolant, Cut width or perimeter, Workpiece length, Stock removed, Rise per tooth, Tooth pitch, Cutting speed, Strokes since regrind, Teeth in cut, Broach length.
   Teeth in cut and broach length come from the broach drawing, so they are known before cutting and are fair inputs.
6. Untick the other outputs (Peak broaching force, Ram power, Surface roughness, Energy per part). They are measured with the result.
7. Train. Broaching then appears in the **Time & Cost Estimator** as "Broaching (from uploaded data)".
8. Optionally, for the same process (choose *Broaching* from the process list): **Ram power (kW)** as *Power while processing*, or **Energy per part (kJ)** as *Energy per part*, for the electricity figures; **Peak broaching force** and **Surface roughness** as *Something else*, shown alongside estimates.
9. In **Optimization**, save a broaching estimate and tick only *Cutting speed* (and *Rise per tooth* if the broach can be changed).

`Part ID`, `Timestamp` and `Notes` start unticked: an identifier, timestamps and a mostly empty column. They are left out even if ticked, and the model's note says so. Hardness has 35 gaps and roughness 20; input gaps are filled, and rows without the predicted value are dropped.

Expected test R² with those settings:

| Predict | Usually selected | Test R² |
|---|---|---|
| Cycle time (s) | Gradient Boosting | about 0.94 |
| Peak broaching force (kN) | Power-law regression | about 0.98 |
| Ram power (kW) | Power-law regression | about 0.89 |
| Surface roughness Ra (um) | Power-law regression | about 0.92 |
| Energy per part (kJ) | Power-law regression | about 0.91 |

## Columns

| Column | Meaning |
|---|---|
| Part ID | Identifier, left out automatically |
| Timestamp | When the part was broached, left out automatically |
| Setup | S01 to S90; use as the group column |
| Operator | 12 names; little effect by design |
| Machine | Vertical pull-down 100 kN, Horizontal 200 kN, Surface broaching 300 kN |
| Broach type | Internal round, Internal spline, Keyway, External surface |
| Material | Steel C45, Alloy steel 42CrMo4, Grey cast iron GG25, Aluminium 7075, Stainless 316 |
| Hardness (HB) | Brinell hardness of the part; 35 values missing |
| Tool material | HSS or Carbide-tipped (carbide runs about 2.5 x faster) |
| Coolant | Neat cutting oil or water-soluble emulsion |
| Cut width or perimeter (mm) | Width for keyways and surfaces; cut perimeter for round holes and splines |
| Workpiece length (mm) | Length broached |
| Stock removed (mm) | Depth removed by the cutting teeth |
| Rise per tooth (mm) | Chip thickness per tooth |
| Tooth pitch (mm) | Distance between teeth |
| Cutting speed (m/min) | Ram speed while cutting |
| Strokes since regrind | Tool wear indicator |
| Teeth in cut, Broach length (mm) | From the broach design |
| **Cycle time (s)** | Output: cutting stroke + return stroke + dwell |
| **Peak broaching force (kN)** | Output |
| **Ram power (kW)** | Output: mean power while cutting |
| **Surface roughness Ra (um)** | Output; 20 values missing on purpose |
| **Energy per part (kJ)** | Output |
| Notes | Occasional operator remarks, mostly empty |

Regenerate with `.venv\Scripts\python data\samples\broaching\make_broaching_dataset.py` (fixed seed, same result each time).
