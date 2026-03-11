import math
from KinematicsModel import KinematicsModel
from Agent import Pose, Twist

def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

def _normalize_angle_pi(theta: float) -> float:
    """Normalize to (-pi, pi]."""
    while theta <= -math.pi:
        theta += 2.0 * math.pi
    while theta > math.pi:
        theta -= 2.0 * math.pi
    return theta


class HolonomicKinematics(KinematicsModel):

    def integrate(self, agent, uDesired: Twist, dt: float):
        if dt <= 0.0:
            raise ValueError(f"dt must be > 0, got {dt}")

        print(f"Kinematic : desired twist : {uDesired.wx}, {uDesired.wy}")
        t = self._clamp_linear_accel(agent, uDesired, dt)
        t = self._clamp_angular_accel(agent, t, dt)


        t = self._clamp_linear_speed(agent, t)
        t = self._clamp_angular_speed(agent, t)


        newPose = self._integrate_pose(agent, t, dt)

        return (newPose, t)

    def _integrate_pose(self, agent, t: Twist, dt: float) -> Pose:
        prevPose = agent.getPose()
        xNew = prevPose.x + t.wx * dt
        yNew = prevPose.y + t.wy * dt
        print(f"Kinematic : new pose  : {xNew} , {yNew}  ----> twist : {t.wx}, {t.wy}")
        thetaNew = _normalize_angle_pi(prevPose.theta + t.omega * dt)
        return Pose(xNew, yNew, thetaNew)

    def _clamp_linear_accel(self, agent, t: Twist, dt: float) -> Twist:
        prevTwist = agent.getTwist()
        pvx, pvy = float(prevTwist.wx), float(prevTwist.wy)

        dvx = float(t.wx) - pvx
        dvy = float(t.wy) - pvy

        dv_mag = math.hypot(dvx, dvy)
        dv_max = float(agent.getLimAccel()) * dt

        if dv_mag > dv_max and dv_mag > 0.0:
            s = dv_max / dv_mag
            vx = pvx + dvx * s
            vy = pvy + dvy * s
            return Twist(vx, vy, float(t.omega))

        return Twist(float(t.wx), float(t.wy), float(t.omega))

    def _clamp_angular_accel(self, agent, t: Twist, dt: float) -> Twist:
        prevOmega = float(agent.getTwist().omega)
        omega_des = float(t.omega)

        domega = omega_des - prevOmega
        domega_max = float(agent.getAlphaMax()) * dt

        omega = prevOmega + _clamp(domega, -domega_max, +domega_max)
        return Twist(float(t.wx), float(t.wy), omega)

    def _clamp_linear_speed(self, agent, t: Twist) -> Twist:
        v_max = float(agent.getLimSpeed())
        speed = math.hypot(float(t.wx), float(t.wy))

        if speed <= v_max or speed == 0.0:
            return t

        s = v_max / speed
        return Twist(float(t.wx) * s, float(t.wy) * s, float(t.omega))

    def _clamp_angular_speed(self, agent, t: Twist) -> Twist:
        omega_max = float(agent.getLimTurn())  # or agent.getOmegaMax()
        omega = _clamp(float(t.omega), -omega_max, +omega_max)
        return Twist(float(t.wx), float(t.wy), omega)
