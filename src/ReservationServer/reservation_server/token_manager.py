from collections import defaultdict, deque


class TokenManager:
    """
    Fair token manager for single-lane corridor access.

    Each corridor has at most one token holder at a time.  The same agent
    can hold the token for at most `fairness_cap` consecutive grants before
    being rotated to the back of the queue.
    """

    def __init__(self, fairness_cap: int = 3, window_size: int = 10):
        self._fairness_cap = fairness_cap
        self._window_size = window_size
        self._holders: dict = {}          # corridor_id -> agent_id | None
        self._queues: dict = defaultdict(deque)   # corridor_id -> deque[str]
        self._hold_counts: dict = defaultdict(int)  # corridor_id -> int

    def grant_token(self, corridor_id: str, agent_id: str) -> bool:
        """
        Try to grant the token for corridor_id to agent_id.

        Returns True if agent_id is (or becomes) the holder after this call.
        """
        self._init(corridor_id)
        holder = self._holders[corridor_id]

        if holder is None:
            # Corridor is free — grant immediately
            self._holders[corridor_id] = agent_id
            self._hold_counts[corridor_id] = 1
            return True

        if holder == agent_id:
            if self._hold_counts[corridor_id] < self._fairness_cap:
                self._hold_counts[corridor_id] += 1
                return True

            # Fairness cap reached — rotate
            q = self._queues[corridor_id]
            if not q:
                # No one waiting; reset cap and keep holder
                self._hold_counts[corridor_id] = 1
                return True

            if agent_id not in q:
                q.append(agent_id)
            next_agent = q.popleft()
            self._holders[corridor_id] = next_agent
            self._hold_counts[corridor_id] = 1
            return next_agent == agent_id

        # Different agent — add to queue if not already there
        q = self._queues[corridor_id]
        if agent_id not in q:
            q.append(agent_id)
        return False

    def release_token(self, corridor_id: str, agent_id: str):
        """Release the token held by agent_id, granting it to the next waiter."""
        self._init(corridor_id)
        if self._holders.get(corridor_id) != agent_id:
            return

        self._holders[corridor_id] = None
        self._hold_counts[corridor_id] = 0

        q = self._queues[corridor_id]
        if q:
            next_agent = q.popleft()
            self._holders[corridor_id] = next_agent
            self._hold_counts[corridor_id] = 1

    def is_token_holder(self, corridor_id: str, agent_id: str) -> bool:
        return self._holders.get(corridor_id) == agent_id

    def _init(self, corridor_id: str):
        if corridor_id not in self._holders:
            self._holders[corridor_id] = None
