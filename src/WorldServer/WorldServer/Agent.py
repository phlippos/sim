from EAgentStates import *  # expects EAgentState with IDLE/EXECUTING/BLOCKED
from collections import namedtuple
import math
from Config import Config

Pose = namedtuple("Pose", ["x", "y", "theta"])
Twist = namedtuple("Twist", ["wx", "wy", "omega"])


class Agent:
    def __init__(
        self,
        agentId: str,
        pose: Pose,
        twist: Twist,
        maxSpeed: float,
        maxAccel: float,
        maxTurn: float,
        alphaMax: float,
        radius: float,
    ):
        # Validate invariants early (fail fast)
        self._check_invariants(radius, maxSpeed, maxAccel, maxTurn, alphaMax)
        self._check_finite_pose(pose)
        self._check_finite_twist(twist)

        self._agentId = agentId

        # State in map frame
        self._pose = Pose(float(pose.x), float(pose.y), float(pose.theta))

        # Actual twist (integrator applied last tick)
        self._twist = Twist(float(twist.wx), float(twist.wy), float(twist.omega))

        # Desired control (set by ORCA/follower before integration)
        self._control = Twist(0.0, 0.0, 0.0)

        # Limits
        self._limSpeed = float(maxSpeed)   # max linear speed magnitude
        self._limAccel = float(maxAccel)   # max linear accel magnitude (m/s^2)
        self._limTurn = float(maxTurn)     # max angular speed magnitude (rad/s)
        self._alphaMax = float(alphaMax) 
        # Footprint (already inflated)
        self._radius = float(radius)

        # FSM  – store enum, NOT .value, so _checkFSMTransition can call .value
        self._state = EAgentState.IDLE

        # Bookkeeping
        self._pathVersion = 0
        self._goalId: int = -1

        # Timestamps (sim time seconds)
        self._lastUpdatedAt = 0.0
        self._stateEnteredAt = 0.0

    # -------------------------
    # Validation helpers
    # -------------------------
    def _check_invariants(self, radius: float, maxSpeed: float, maxAccel: float, maxTurn: float,alphaMax: float) -> None:
        if radius <= 0:
            raise ValueError(f"radius must be > 0, got {radius}")
        if maxSpeed <= 0:
            raise ValueError(f"maxSpeed must be > 0, got {maxSpeed}")
        if maxAccel <= 0:
            raise ValueError(f"maxAccel must be > 0, got {maxAccel}")
        if maxTurn <= 0:
            raise ValueError(f"maxTurn must be > 0, got {maxTurn}")
        if alphaMax <= 0:
            raise ValueError(f"alphaMax must be > 0, got {alphaMax}")
    def _check_finite_pose(self, pose: Pose) -> None:
        if not (math.isfinite(pose.x) and math.isfinite(pose.y) and math.isfinite(pose.theta)):
            raise ValueError(f"Pose contains NaN/Inf: {pose}")

    def _check_finite_twist(self, twist: Twist) -> None:
        if not (math.isfinite(twist.wx) and math.isfinite(twist.wy) and math.isfinite(twist.omega)):
            raise ValueError(f"Twist contains NaN/Inf: {twist}")

    def _get_dt(self) -> float:
        """
        Get simulation delta time.
        Adjust this if your Config API differs.
        """
        if hasattr(Config, "get"):
            dt = Config.get("DELTA_TIME")
        elif hasattr(Config, "__get__"):
            dt = Config.__get__("DELTA_TIME")
        else:
            raise AttributeError("Config has neither .get nor .__get__")

        dt = float(dt)
        if dt <= 0 or not math.isfinite(dt):
            raise ValueError(f"DELTA_TIME must be finite and > 0, got {dt}")
        return dt

    # -------------------------
    # Getters / setters
    # -------------------------
    def getAgentId(self):
        return self._agentId

    def getPose(self):
        return self._pose

    def setPose(self, pose: Pose, now: float | None = None):
        self._check_finite_pose(pose)
        self._pose = Pose(float(pose.x), float(pose.y), float(pose.theta))
        if now is not None:
            self._lastUpdatedAt = float(now)

    def getTwist(self):
        return self._twist

    def setTwist(self, twist: Twist, now: float | None = None):
        """
        Set ACTUAL twist (integrator output). This clamps linear accel+speed and clamps Omega speed.
        """
        self._check_finite_twist(twist)
        self._twist = twist
        if now is not None:
            self._lastUpdatedAt = float(now)

    def getControl(self):
        return self._control

    def setControl(self, control: Twist, now: float | None = None):
        """
        Set DESIRED control (planner/ORCA output). Does NOT mutate actual twist.
        You may optionally clamp desired control too, but keep it separate from actual.
        """
        self._check_finite_twist(control)
        self._control = Twist(float(control.wx), float(control.wy), float(control.omega))
        #print(f"control setted : {self._control}")
        if now is not None:
            self._lastUpdatedAt = float(now)

    def getState(self) -> int:
        """Returns the current FSM state as an int (EAgentState.value)."""
        return self._state.value

    def setState(self, newState, now: float | None = None):
        """
        Enforces allowed FSM transitions:
          Idle -> Executing
          Executing -> Idle
          Executing <-> Blocked

        Accepts either an EAgentState enum or its int value.
        """
        # Normalize to enum so _state is always an EAgentState
        print(f"agent new state : {newState}")
        if isinstance(newState, int):
            newState = EAgentState(newState)

        if self._state == newState:
            return  # no-op

        self._checkFSMTransition(newState)
        self._state = newState
        print(f"agent set state : {self._state}")
        if now is not None:
            self._stateEnteredAt = float(now)
            self._lastUpdatedAt = float(now)

    def getLastUpdatedAt(self):
        return self._lastUpdatedAt

    def getStateEnteredAt(self):
        return self._stateEnteredAt

    def getPathVersion(self):
        return self._pathVersion

    def setPathVersion(self, pathVersion: int, now: float | None = None):
        self._pathVersion = int(pathVersion)
        if now is not None:
            self._lastUpdatedAt = float(now)

    def getGoalId(self):
        return self._goalId

    def setGoalId(self, goalId: int, now: float | None = None):
        self._goalId = int(goalId)
        if now is not None:
            self._lastUpdatedAt = float(now)
    def getLimAccel(self):
        return self._limAccel
    def getLimSpeed(self):
        return self._limSpeed
    def getAlphaMax(self):
        return self._alphaMax
    def getLimTurn(self):
        return self._limTurn

    # -------------------------
    # FSM validation
    # -------------------------
    def _checkFSMTransition(self, newState: "EAgentState") -> None:
        cur = self._state.value   # _state is always EAgentState enum
        ns  = newState.value      # newState normalized to enum in setState()

        IDLE = EAgentState.IDLE.value
        EXEC = EAgentState.EXECUTING.value
        BLKD = EAgentState.BLOCKED.value

        allowed = {
            (IDLE, EXEC),
            (EXEC, IDLE),
            (EXEC, BLKD),
            (BLKD, EXEC),
        }

        if (cur, ns) not in allowed:
            raise ValueError(f"Illegal Agent FSM transition: {cur} -> {ns}")

