# Slotting: sample data for the Train a Model page

**Synthetic test data, not measurements.** `make_slotting_dataset.py` generates it from textbook machining relations (Kienzle cutting force, rpm and feed formulas, pass count) with random scatter, batch-to-batch variation and tool wear. Use it to try the feature, never for real quoting.

Process: full-width slot milling with a flat end mill on a vertical machining centre. 600 runs in 40 batches. One batch is one machine, material, coolant and tool on one shift.

| File | Contents |
|---|---|
| `slotting_trials.csv` | All 19 columns |
| `slotting_trials.xlsx` | Same data, sheet `Trials`, plus an `About` sheet |
| `slotting_trials.pdf` | 12 columns over several pages, to test PDF reading |

## How to test

1. Open **Train a Model** and upload one of the files.
2. Process: **New process…**, name it `Slotting`.
3. Column to predict: one of the outputs below.
4. Group column: `Batch`.
5. Inputs: Machine, Material, Coolant, Tool diameter, Flutes, Slot length, Slot depth, Cutting speed, Feed per tooth, Tool wear VB.
6. Untick the other output columns, plus Spindle speed, Table feed and Passes. They are worked out from the inputs or measured at the same time as the result, so they would give away the answer.

7. For **Machining time (s)**, "This column measures" is set to *Processing time per part*, unit s, automatically. Train it: Slotting then appears in the **Time & Cost Estimator** dropdown as "Slotting (from uploaded data)".
8. Optionally train **Spindle power (kW)** for the same process (choose *Slotting* from the process list) as *Power while processing*. The estimator then uses it for electricity instead of the machine's load factor.

Expected test R² with those settings: machining time about 0.91, spindle power about 0.86, surface roughness about 0.94, energy per slot about 0.93.

## Columns

| Column | Meaning |
|---|---|
| Run | Row number, ignored automatically |
| Batch | B01 to B40; use as the group column |
| Machine | VMC-1 (11 kW), VMC-2 (7.5 kW), VMC-3 (15 kW) |
| Material | Aluminium 6061, Brass C360, Mild steel 1018, Stainless 304 |
| Coolant | Flood, MQL, Dry |
| Tool diameter (mm) | 6 to 20; slot width equals tool diameter |
| Flutes | 2, 3 or 4 |
| Slot length (mm), Slot depth (mm) | Slot geometry |
| Cutting speed (m/min), Feed per tooth (mm) | Cutting parameters |
| Tool wear VB (mm) | Flank wear; grows through each batch |
| Spindle speed (rpm), Table feed (mm/min), Passes | Derived from the inputs (spindle capped at 10 000 rpm) |
| **Machining time (s)** | Output: cutting time for the slot, all passes, including retracts |
| **Spindle power (kW)** | Output: mean spindle power while cutting |
| **Surface roughness Ra (um)** | Output: slot floor roughness; 9 values missing on purpose |
| **Energy per slot (kJ)** | Output: spindle power × machining time |

Regenerate with `.venv\Scripts\python data\samples\slotting\make_slotting_dataset.py` (fixed seed, same result each time).
