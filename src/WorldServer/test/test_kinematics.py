import math
import pytest

from Agent import Agent, Pose, Twist
from HolonomicKinematics import HolonomicKinematics


def _make_agent(
    x=0.0, y=0.0, theta=0.0,
    wx=0.0, wy=0.0, omega=0.0,
    max_speed=1.0, max_accel=5.0, max_turn=3.0, alpha_max=10.0, radius=0.3,
):
    return Agent(
        agentId="test_agent",
        pose=Pose(x, y, theta),
        twist=Twist(wx, wy, omega),
        maxSpeed=max_speed,
        maxAccel=max_accel,
        maxTurn=max_turn,
        alphaMax=alpha_max,
        radius=radius,
    )


DT = 0.1
KIN = HolonomicKinematics()


class TestStraightLine:
    def test_final_position(self):
        """Agent drives at 1 m/s for 10 ticks → x≈1.0, y≈0, heading unchanged."""
        agent = _make_agent(max_speed=2.0, max_accel=50.0)
        cmd = Twist(1.0, 0.0, 0.0)
        for _ in range(10):
            new_pose, new_twist = KIN.integrate(agent, cmd, DT)
            agent._pose = new_pose
            agent._twist = new_twist

        assert abs(agent._pose.x - 1.0) < 1e-6
        assert abs(agent._pose.y) < 1e-9
        assert abs(agent._pose.theta) < 1e-9


class TestTurnInPlace:
    def test_heading_change(self):
        """Agent rotates at 1 rad/s for 10 ticks → heading≈1.0 rad, position unchanged."""
        agent = _make_agent(max_turn=5.0, alpha_max=50.0)
        cmd = Twist(0.0, 0.0, 1.0)
        for _ in range(10):
            new_pose, new_twist = KIN.integrate(agent, cmd, DT)
            agent._pose = new_pose
            agent._twist = new_twist

        assert abs(agent._pose.x) < 1e-9
        assert abs(agent._pose.y) < 1e-9
        assert abs(agent._pose.theta - 1.0) < 1e-6

    def test_angle_normalized(self):
        """Heading wraps to (-π, π] — one full rotation minus a bit."""
        agent = _make_agent(max_turn=50.0, alpha_max=500.0)
        cmd = Twist(0.0, 0.0, 40.0)  # very fast, 40 rad/s (clamped to max_turn=50)
        new_pose, _ = KIN.integrate(agent, cmd, DT)
        assert -math.pi < new_pose.theta <= math.pi


class TestSpeedClamp:
    def test_linear_speed_clamped(self):
        """Command far above max_speed is clipped; resulting speed == max_speed."""
        agent = _make_agent(max_speed=1.0, max_accel=9999.0)
        cmd = Twist(999.0, 999.0, 0.0)
        _, new_twist = KIN.integrate(agent, cmd, DT)
        speed = math.hypot(new_twist.wx, new_twist.wy)
        assert speed <= 1.0 + 1e-9

    def test_angular_speed_clamped(self):
        """Omega command above max_turn is clipped to max_turn."""
        agent = _make_agent(max_turn=2.0, alpha_max=9999.0)
        cmd = Twist(0.0, 0.0, 999.0)
        _, new_twist = KIN.integrate(agent, cmd, DT)
        assert abs(new_twist.omega) <= 2.0 + 1e-9


class TestAccelClamp:
    def test_linear_accel_ramp(self):
        """From rest, one tick at max_speed command → speed ≤ max_accel * dt."""
        max_accel = 2.0
        dt = DT
        agent = _make_agent(max_speed=10.0, max_accel=max_accel)
        cmd = Twist(10.0, 0.0, 0.0)
        _, new_twist = KIN.integrate(agent, cmd, DT)
        speed = math.hypot(new_twist.wx, new_twist.wy)
        assert speed <= max_accel * dt + 1e-9

    def test_angular_accel_ramp(self):
        """From rest, one tick at high omega → |omega| ≤ alpha_max * dt."""
        alpha_max = 3.0
        agent = _make_agent(max_turn=50.0, alpha_max=alpha_max)
        cmd = Twist(0.0, 0.0, 50.0)
        _, new_twist = KIN.integrate(agent, cmd, DT)
        assert abs(new_twist.omega) <= alpha_max * DT + 1e-9

    def test_accel_before_speed_clamp_ordering(self):
        """Accel limit is applied BEFORE speed limit: no overshoot through accel reset."""
        agent = _make_agent(max_speed=1.0, max_accel=0.5)
        # After many ticks the agent should reach exactly max_speed, not exceed it.
        cmd = Twist(10.0, 0.0, 0.0)
        for _ in range(30):
            new_pose, new_twist = KIN.integrate(agent, cmd, DT)
            agent._pose = new_pose
            agent._twist = new_twist
            speed = math.hypot(new_twist.wx, new_twist.wy)
            assert speed <= 1.0 + 1e-9
