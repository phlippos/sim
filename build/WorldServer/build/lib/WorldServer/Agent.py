from EAgentState import *

class Agent:
    def __init__(self, agentId : str, pose : tuple(x,y,theta), twist : tuple(wx,wy,omega), maxSpeed : float,maxAccel: float,maxTurn : float, radius : float):
        self._agentId = agentId
        self._pose = pose
        self._twist = twist
        self._limSpeed = maxSpeed
        self._limAccel = maxAccel
        self._limTurn = maxTurn
        self._radius = radius
        self._state = EAgentState.IDLE.value
        self._pathVersion = 0
        self._lastUpdatedAt = 0

    def getAgentId(self):
        return self._agentId
    def getPose(self):
        return self._pose
    def setPose(self,pose):
        self._pose = pose
    def getTwist(self):
        return self._twist
    def setTwist(self,twist):
        self._twist = twist
    def getState(self):
        return self._state
    def setState(self,state):
        self._state = state
    def getLastUpdatedAt(self):
        return self._lastUpdatedAt
    def setLastUpdated(self,lastUpdatedAt):
        self._lastUpdatedAt = lastUpdatedAt

