import copy

from GridMap import *


class WorldModel:
    """
    `WorldModel` is the **authoritative, in-memory state** of your simulated world. It is _not_ a ROS node; it’s a data model used **inside** `world_node`. It must be **deterministic**, **fast**, and **boringly predictable**, because every tick reads/writes here.
    """

    def __init__(self):

        self._agents = dict() # agen_id key : agent_obj val
        self._ordersInFlight = list()
        self._grid = GridMap()
        self._assignedPaths = dict() # agent_id key, timestampedpath val 
        self._current_t = 0
        self._pendingAssignPath = []
        self._pendingStateUpdate = []
        #self._pendingEvents = []

    def getAgent(self,agentId):
        return copy.deepCopy(self._agents.get(agentId,None))

    def upsertAgent(self,newAgentState):
        agent = self._agents[newAgentState.getAgentId()]
        agent.setPose(newAgentState.getPose())
        agent.setTwist(newAgentState.getTwist())
        agent.setLastUpdatedAt(self.current_time)

    def forEachAgent(self,f):
        for agent in self.agents.values():
            f(agent)

    def countAgents(self):
        return len(self.agents)

    def assignPath(self,agentId, timedPath, v):
        self.assisgnedPaths[agentId] = {
                "timedPath" : timedPath,
                "version" : v
                }

    def getAssignedPath(self,agentId):
        return copy.deepCopy(self.assignedPaths.get(agentId,None))

    def getGrid(self):
        return copy.deepCopy(self._grid)

    def enqueueAssignPath(self,agentId,timedPath,v):
        self._pendingAssignPath.append((agentId,timedPath,v))
    def enqueueUpsertAgent(self,newAgentState):
        self._pendingStateUpdate.append(newAgentState)

    def beginTick(self, t): ## read phase
        self._current_t = t
        self._pendingAssignPath.clear()
        self._pendingStateUpdate.clear()
        # self._pendingEvents.clear()

    def commitTick(self,t): ## write phase
        funcs = [self.upsertAgent] * len(self._pendingStateUpdate) + [self.assignPath] * len(self._pendingAssignPath)
        params = self._pendingStateUpdate + self._pendingAssignPath

        WorldModel.applfuncs(funcs,params)


    @staticmethod
    def applyfuncs(f,paramlist):
        for func,params in zip(f,paramlist):
            func(*params)

