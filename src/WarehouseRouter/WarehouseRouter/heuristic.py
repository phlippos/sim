from abc import ABC, abstractmethod


class Heuristic(ABC):

    @abstractmethod
    def estimate(self, cell, goal, time_slot: int) -> float:
        """Estimate cost from cell to goal; time_slot is relative to t0."""


class ManhattanHeuristic(Heuristic):

    def estimate(self, cell, goal, time_slot: int) -> float:
        return abs(cell.x - goal.x) + abs(cell.y - goal.y) + time_slot * 0.001
