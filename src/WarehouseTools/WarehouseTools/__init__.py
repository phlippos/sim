"""
kpi_collector — Streaming KPI metrics for warehouse AMR experiments.

Usage in worldserver:
    from kpi_collector import KPIAccumulator

    kpi = KPIAccumulator(config={"output_dir": "results/s0/"})

    # Each tick:
    kpi.beginTick(t, dt)
    ...
    kpi.recordAgentStates(world)
    kpi.endTick(t)

    # Events:
    kpi.recordOrderCreated(order_id, t)
    kpi.recordOrderCompleted(order_id, agent_id, t)

    # End of run:
    kpi.printSummary()
    kpi.exportAll("results/s0_mapA_high/")
"""

from WarehouseTools.accumulator import KPIAccumulator
from WarehouseTools.stats import StreamingStat, PercentileTracker
from WarehouseTools.events import CollisionEvent, GridlockEvent

__all__ = [
    "KPIAccumulator",
    "StreamingStat",
    "PercentileTracker",
    "CollisionEvent",
    "GridlockEvent",
]