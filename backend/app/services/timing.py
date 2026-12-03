"""Manufacturing time engine: machine occupancy, operator labour and parallel work kept apart."""
from dataclasses import dataclass
from math import ceil


@dataclass
class JobTiming:
    batch_qty: int = 1
    scrap_rate: float = 0.0            # fraction of starts rejected
    setup_min: float = 0.0
    changeover_min: float = 0.0
    load_s: float = 0.0
    unload_s: float = 0.0
    inspect_s: float = 0.0
    inspect_fraction: float = 1.0
    inspect_parallel: bool = True      # inspected while the machine runs the next part
    tool_change_min: float = 0.0
    operators: float = 1.0
    setup_operators: float = 1.0
    attended_fraction: float = 1.0     # share of processing time an operator must be present


def compute_time(process_s: float, j: JobTiming, tool_life_parts: float | None = None) -> dict:
    if j.batch_qty < 1:
        raise ValueError("Batch quantity must be at least 1.")
    if not 0 <= j.scrap_rate < 1:
        raise ValueError("Scrap rate must be between 0 and 1.")
    starts = ceil(j.batch_qty / (1 - j.scrap_rate) - 1e-9)
    tool_changes = 0 if not tool_life_parts else max(0, ceil(starts / tool_life_parts - 1e-9) - 1)
    setup, change = j.setup_min * 60, j.changeover_min * 60
    load, proc, unload = j.load_s * starts, process_s * starts, j.unload_s * starts
    tool = tool_changes * j.tool_change_min * 60
    insp = j.inspect_s * ceil(starts * j.inspect_fraction - 1e-9)
    insp_on_machine = 0 if j.inspect_parallel else insp
    occupancy = setup + change + load + proc + unload + tool + insp_on_machine
    # Operators can inspect during unattended machine time, but not faster than it exists.
    attended = proc * j.attended_fraction
    idle_window = proc - attended
    labour = (setup + change) * j.setup_operators + (load + unload + attended) * j.operators + tool + insp
    completion = occupancy + (max(0.0, insp - idle_window) if j.inspect_parallel and j.operators <= 1 else 0)
    return {
        "starts": starts, "scrapped": starts - j.batch_qty, "tool_changes": tool_changes,
        "setup_s": setup, "changeover_s": change, "loading_s": load, "processing_s": proc, "unloading_s": unload, "tool_change_s": tool, "inspection_s": insp,
        "machine_occupancy_s": occupancy, "active_machining_s": proc, "idle_machine_s": occupancy - proc,
        "labour_s": labour, "setup_labour_s": (setup + change) * j.setup_operators, "processing_labour_s": (load + unload + attended) * j.operators + tool, "inspection_labour_s": insp,
        "parallel_s": min(insp, idle_window) if j.inspect_parallel else 0.0,
        "cycle_s": j.load_s + process_s + j.unload_s, "per_component_s": occupancy / j.batch_qty, "batch_completion_s": completion,
        "throughput_per_h": 3600 * j.batch_qty / occupancy if occupancy else 0.0,
    }
