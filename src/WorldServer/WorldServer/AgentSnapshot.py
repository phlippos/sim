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
    state: EAgentState 
