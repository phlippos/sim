# worldserver/integrator.py

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from Agent import Pose, Twist
from EAgentStates import EAgentState


@dataclass(frozen=True)
class RejectionRecord:
    tick: float
    agent_id: str
    reason: str
    attempted_pose: Pose
    attempted_cell: Any | None = None  # GridMap Cell (duck-typed)


class DynamicsIntegrator:
    """
    Deterministic per-tick dynamics integrator.

    Inputs:
      - world: WorldModel
      - kinematics: KinematicsModel (Strategy)
      - dt: float
      - collision_checker: optional, duck-typed

    Determinism:
      - Agents iterated in sorted(agent_id) order each tick.

    Per-agent loop:
      - u_desired = agent.control (world-frame for holonomic); if Idle or missing => zeros
      - (new_pose, new_twist) = kinematics.integrate(agent, u_desired, dt)
      - Static safety gate against map: reject if OOB/blocked
      - Optional micro-policy: prevent exact overlaps (epsilon) deterministically
      - Enqueue world.enqueueUpsertAgent(agent_next)

    After loop:
      - world.commitTick()

    Clamping rules:
      - Implemented inside KinematicsModel:
          Accel clamp (toward desired) THEN speed clamp.
    """

    def __init__(
        self,
        world: Any,
        kinematics: Any,
        dt: float,
        collision_checker: Optional[Any] = None,
        overlap_epsilon: float = 1e-6,
        log_fn=print,
    ):
        if dt <= 0.0:
            raise ValueError(f"dt must be > 0, got {dt}")

        self._world = world
        self._kin = kinematics
        self._dt = float(dt)
        self._collision_checker = collision_checker
        self._eps = float(overlap_epsilon)
        self._log = log_fn

        self._logged_order_once = False
        self._rejections: List[RejectionRecord] = []
        self._rejection_counts: Dict[str, int] = {}

    # -------------------------
    # Public API
    # -------------------------
    def step(self, tick_time: float) -> None:
        """
        Run one tick at sim time = tick_time (seconds).
        Caller should publish /clock before this, per project tick order.
        """
        t = float(tick_time)
        dt = self._dt


        agents_dict = getattr(self._world, "_agents", None)
        if agents_dict is None or not isinstance(agents_dict, dict):
            raise AttributeError("WorldModel must expose a dict _agents")

        agent_ids = sorted(agents_dict.keys())

        if not self._logged_order_once:
            self._log(f"[DynamicsIntegrator] deterministic agent order: {agent_ids}")
            self._logged_order_once = True

        # Track accepted poses this tick for optional overlap micro-policy
        accepted_poses: Dict[str, Pose] = {}

        for agent_id in agent_ids:
            agent_prev = self._world.getAgent(agent_id)
            if agent_prev is None:
                continue

            prev_pose: Pose = agent_prev.getPose()
            prev_state = agent_prev.getState()

            # Desired control: zeros if Idle or missing
            u_des = self._desired_control_or_zero(agent_prev, prev_state)

            # Integrate via kinematics strategy
            new_pose, new_twist = self._kin.integrate(agent_prev, u_des, dt)
            print(f"new pose : {new_pose.x} , {new_pose.y}")
            # Static safety gate against map
            ok, reason, cell = self._static_safety_ok(new_pose)

            # Optional collision checker hook (duck-typed)
            if ok and self._collision_checker is not None:
                # expected: collision_checker.is_pose_valid(agent, pose, world) -> bool
                try:
                    ok = bool(self._collision_checker.is_pose_valid(agent_prev, new_pose, self._world))
                except Exception:
                    ok = False
                    reason = "collision_checker_error"
                if not ok and reason == "ok":
                    reason = "collision_checker_reject"

            agent_next = agent_prev  # world.getAgent() returns a copy; safe to mutate

            if not ok:
                self._apply_rejection(
                    agent_next=agent_next,
                    prev_pose=prev_pose,
                    prev_state=prev_state,
                    tick=t,
                    reason=reason,
                    attempted_pose=new_pose,
                    attempted_cell=cell,
                )
                self._compat_shadow_fields(agent_next)  # safe even if not needed
                self._world.enqueueUpsertAgent(agent_next)
                continue

            # Accept move
            agent_next.setPose(new_pose, now=t)
            agent_next.setTwist(new_twist, now=t)

            # Optional micro-policy: prevent near-identical overlaps deterministically
            # Earlier agents in sorted order "win"
            if self._eps > 0.0:
                for other_id, other_pose in accepted_poses.items():
                    if self._poses_too_close(agent_next.getPose(), other_pose, self._eps):
                        self._apply_rejection(
                            agent_next=agent_next,
                            prev_pose=prev_pose,
                            prev_state=prev_state,
                            tick=t,
                            reason="overlap_epsilon",
                            attempted_pose=new_pose,
                            attempted_cell=None,
                        )
                        break

            accepted_poses[agent_id] = agent_next.getPose()

            self._compat_shadow_fields(agent_next)  # safe even if not needed
            self._world.enqueueUpsertAgent(agent_next)


    def getRejections(self) -> List[RejectionRecord]:
        return list(self._rejections)

    def getRejectionCounts(self) -> Dict[str, int]:
        return dict(self._rejection_counts)

    # -------------------------
    # Internals
    # -------------------------
    def _desired_control_or_zero(self, agent: Any, state: Any) -> Twist:
        zero = Twist(0.0, 0.0, 0.0)
        print(f"dynamic : state {state}")
        if state == EAgentState.IDLE.value:
            return zero

        get_ctrl = getattr(agent, "getControl", None)
        if not callable(get_ctrl):
            return zero

        ctrl = agent.getControl()
        if ctrl is None:
            return zero

        # Defensive: accept either .omega or .Omega naming
        omega = getattr(ctrl, "omega", None)
        if omega is None:
            omega = getattr(ctrl, "Omega", 0.0)

        try:
            return Twist(float(ctrl.wx), float(ctrl.wy), float(omega))
        except Exception:
            return zero

    def _static_safety_ok(self, pose: Pose) -> Tuple[bool, str, Any | None]:
        grid = getattr(self._world, "_grid", None)
        if grid is None:
            raise AttributeError("WorldModel must expose _grid (GridMap)")

        cell = grid.worldToCell(pose.x, pose.y)
        if cell is None:
            return (False, "out_of_bounds", None)

        # If your GridMap already encodes unknown/occupied as blocked, isFree() is enough.
        if not grid.isFree(cell):
            return (False, "blocked_cell", cell)

        return (True, "ok", cell)

    def _apply_rejection(
        self,
        agent_next: Any,
        prev_pose: Pose,
        prev_state: Any,
        tick: float,
        reason: str,
        attempted_pose: Pose,
        attempted_cell: Any | None,
    ) -> None:
        # Reject move: keep previous pose, set twist to zero, try mark Blocked
        agent_next.setPose(prev_pose, now=tick)
        agent_next.setTwist(Twist(0.0, 0.0, 0.0), now=tick)

        try:
            agent_next.setState(EAgentState.BLOCKED.value, now=tick)
        except Exception:
            # If transition illegal (e.g. Idle->Blocked), preserve old state
            try:
                agent_next.setState(prev_state, now=tick)
            except Exception:
                pass

        self._record_rejection(tick, agent_next.getAgentId(), reason, attempted_pose, attempted_cell)

    def _record_rejection(
        self,
        tick: float,
        agent_id: str,
        reason: str,
        attempted_pose: Pose,
        attempted_cell: Any | None,
    ) -> None:
        self._rejections.append(
            RejectionRecord(
                tick=float(tick),
                agent_id=str(agent_id),
                reason=str(reason),
                attempted_pose=attempted_pose,
                attempted_cell=attempted_cell,
            )
        )
        self._rejection_counts[reason] = self._rejection_counts.get(reason, 0) + 1

    @staticmethod
    def _poses_too_close(p1: Pose, p2: Pose, eps: float) -> bool:
        dx = float(p1.x) - float(p2.x)
        dy = float(p1.y) - float(p2.y)
        return (dx * dx + dy * dy) < (eps * eps)

    @staticmethod
    def _compat_shadow_fields(agent_obj: Any) -> None:
        """
        Optional compatibility shim.
        If any legacy code expects `agent.pose.x` or `agent.state`,
        we provide shadow public fields matching getters.
        Safe to keep; safe to remove once everything uses getters.
        """
        try:
            agent_obj.pose = agent_obj.getPose()
        except Exception:
            pass
        try:
            agent_obj.state = agent_obj.getState()
        except Exception:
            pass
