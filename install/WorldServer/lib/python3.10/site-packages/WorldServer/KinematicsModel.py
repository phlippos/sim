from abc import ABC, abstractmethod

class KinematicsModel(ABC):
    @abstractmethod
    def integrate(self, agent, uDesired, dt):
        pass
