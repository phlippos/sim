"""
AvoidanceFactory  —  creates the collision avoidance policy from a config string.

Usage:
    policy = AvoidanceFactory.create("ORCA", config={"tau": 2.0})

    # In tick loop:
    policy.step(world, preferred_velocities, t, dt)

Scenario YAML:
    policy:
      avoidance: "ORCA"    # "none" | "VO" | "RVO" | "ORCA"
      tau: 2.0
      neighbor_dist: 5.0
      max_neighbors: 10
"""

from .CollisionAvoidanceBase import CollisionAvoidanceBase
from .NoAvoidance import NoAvoidance
from .VOAvoidance import VOAvoidance
from .RVOAvoidance import RVOAvoidance
from .ORCAAvoidance import ORCAAvoidance
from .PIBTAvoidance import PIBTAvoidance


# Registry: name → class
_REGISTRY = {
    "none": NoAvoidance,
    "vo":   VOAvoidance,
    "rvo":  RVOAvoidance,
    "orca": ORCAAvoidance,
    "pibt": PIBTAvoidance,
}


class AvoidanceFactory:

    @staticmethod
    def create(name: str, config: dict = None) -> CollisionAvoidanceBase:
        """
        Create a collision avoidance policy by name.

        Args:
            name:   "none" | "VO" | "RVO" | "ORCA" (case-insensitive)
            config: dict passed to the policy constructor
                    (tau, neighbor_dist, max_neighbors, safety_buffer)

        Returns:
            A CollisionAvoidanceBase subclass instance.

        Raises:
            ValueError if name is not recognized.
        """
        key = name.strip().lower()

        if key not in _REGISTRY:
            available = ", ".join(sorted(_REGISTRY.keys()))
            raise ValueError(
                f"Unknown avoidance policy '{name}'. "
                f"Available: {available}"
            )

        cls = _REGISTRY[key]
        instance = cls(config=config)
        print(f"[AvoidanceFactory] Created policy: {instance.name()}")
        return instance

    @staticmethod
    def available() -> list:
        """List of available policy names."""
        return sorted(_REGISTRY.keys())

    @staticmethod
    def register(name: str, cls: type) -> None:
        """
        Register a custom policy at runtime.
        Useful for experiments with custom variants.
        """
        _REGISTRY[name.strip().lower()] = cls
