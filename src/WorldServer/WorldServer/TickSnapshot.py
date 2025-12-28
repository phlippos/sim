from dataclasses import dataclass
from typing import Tuple


from AgentSnapshot import *



@dataclass(frozen = True)
class TickSnapshot:
    tick: float
    mapHash: str
    mapVersion: int
    agents: Tuple[AgentSnapshot, ...]
