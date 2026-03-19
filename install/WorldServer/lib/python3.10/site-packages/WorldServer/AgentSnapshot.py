from dataclasses import dataclass
from EAgentStates import *

@dataclass(frozen = True)
class AgentSnapshot:
    agentId: int
    x: float
    y: float
    theta: float
    wx: float
    wy: float
    omega: float
    state: int
    has_active_path: bool
    path_version: int
    radius: float
