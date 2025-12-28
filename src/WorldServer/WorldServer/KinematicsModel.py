from abc import ABC, abstractMethod

class KinematicsModel(ABC):
    @abstractmethod
    def integrate(self, agent, uDesired, dt):
        pass
