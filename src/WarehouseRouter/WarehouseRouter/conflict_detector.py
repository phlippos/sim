class ConflictDetector:
    """Checks cell reservations without committing."""

    @staticmethod
    def dry_run(agent_id: str, cells: list, t_start: int, reservation_fn) -> list:
        """
        Call reservation_fn and return any conflicts without committing.

        reservation_fn(agent_id, cells, t_start) -> (can_reserve, conflicts).
        Returns an empty list when the segment is safe.
        """
        can_reserve, conflicts = reservation_fn(agent_id, cells, t_start)
        return [] if can_reserve else list(conflicts)
