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

        Three-pass physical overlap prevention:
          Pass 1 — compute all proposed poses (kinematics + static safety).
          Pass 2 — pairwise check: if dist(proposed_i, proposed_j) < r_i + r_j,
                   cancel BOTH robots for this frame (symmetric, policy-agnostic).
          Pass 3 — commit only non-blocked proposals.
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

        # ── Pass 1: compute all proposed poses ──────────────────────────
        proposals: Dict[str, Any] = {}

        for agent_id in agent_ids:
            agent_prev = self._world.getAgent(agent_id)
            if agent_prev is None:
                continue

            prev_pose: Pose = agent_prev.getPose()
            prev_state = agent_prev.getState()
            u_des = self._desired_control_or_zero(agent_prev, prev_state)
            new_pose, new_twist = self._kin.integrate(agent_prev, u_des, dt)
            ok, reason, cell = self._static_safety_ok(new_pose)

            if ok and self._collision_checker is not None:
                try:
                    ok = bool(self._collision_checker.is_pose_valid(agent_prev, new_pose, self._world))
                except Exception:
                    ok = False
                    reason = "collision_checker_error"
                if not ok and reason == "ok":
                    reason = "collision_checker_reject"

            proposals[agent_id] = {
                "agent":      agent_prev,   # getAgent() returns a copy; safe to mutate
                "prev_pose":  prev_pose,
                "prev_state": prev_state,
                "new_pose":   new_pose,
                "new_twist":  new_twist,
                "ok":         ok,
                "reason":     reason,
                "cell":       cell,
                "radius":     agent_prev.getRadius(),
            }

        # ── Pass 2: physical overlap prevention ─────────────────────────
        # Symmetric: if proposed positions overlap, cancel BOTH robots.
        physically_blocked: set = set()
        ok_ids = [aid for aid in agent_ids if proposals.get(aid, {}).get("ok", False)]

        for i in range(len(ok_ids)):
            for j in range(i + 1, len(ok_ids)):
                aid, bid = ok_ids[i], ok_ids[j]
                pa = proposals[aid]["new_pose"]
                pb = proposals[bid]["new_pose"]
                min_dist = proposals[aid]["radius"] + proposals[bid]["radius"]
                dx = pa.x - pb.x
                dy = pa.y - pb.y
                if dx * dx + dy * dy < min_dist * min_dist:
                    physically_blocked.add(aid)
                    physically_blocked.add(bid)
                    self._log(
                        f"[DynamicsIntegrator][PHYSICAL_OVERLAP] t={t:.2f} "
                        f"agents ({aid},{bid}) "
                        f"dist={(dx*dx+dy*dy)**0.5:.4f} < {min_dist:.4f}"
                    )

        # ── Pass 3: commit results ───────────────────────────────────────
        for agent_id in agent_ids:
            p = proposals.get(agent_id)
            if p is None:
                continue

            agent_next = p["agent"]

            if not p["ok"]:
                self._apply_rejection(
                    agent_next=agent_next,
                    prev_pose=p["prev_pose"],
                    prev_state=p["prev_state"],
                    tick=t,
                    reason=p["reason"],
                    attempted_pose=p["new_pose"],
                    attempted_cell=p["cell"],
                )
            elif agent_id in physically_blocked:
                self._apply_rejection(
                    agent_next=agent_next,
                    prev_pose=p["prev_pose"],
                    prev_state=p["prev_state"],
                    tick=t,
                    reason="physical_overlap",
                    attempted_pose=p["new_pose"],
                    attempted_cell=p["cell"],
                    preserve_state=True,
                )
            else:
                agent_next.setPose(p["new_pose"], now=t)
                agent_next.setTwist(p["new_twist"], now=t)

            self._compat_shadow_fields(agent_next)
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
        preserve_state: bool = False,
    ) -> None:
        # Reject move: keep previous pose, set twist to zero.
        agent_next.setPose(prev_pose, now=tick)
        agent_next.setTwist(Twist(0.0, 0.0, 0.0), now=tick)

        if preserve_state:
            # For agent-agent overlaps: restore previous FSM state unchanged
            # so the avoidance layer (ORCA/RVO) can resolve it next tick.
            try:
                agent_next.setState(prev_state, now=tick)
            except Exception:
                pass
        else:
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
