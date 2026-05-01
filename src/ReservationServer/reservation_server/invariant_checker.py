class InvariantChecker:
    """
    Off-hot-path invariant verifier for ReservationTable.

    All methods return a list of human-readable violation strings.
    An empty list means no violations were detected.
    """

    def check_no_double_book(self, table) -> list:
        """Verify that no two agents share the same (cell, slot) key."""
        violations = []
        seen: dict = {}
        for agent, keys in table.agent_keys.items():
            for key in keys:
                if key in seen:
                    violations.append(
                        f'Double booking at {key}: {seen[key]} and {agent}')
                else:
                    seen[key] = agent
        return violations

    def check_no_swap(self, table) -> list:
        """Detect head-on swap pairs across adjacent (modular) time slots."""
        violations = []
        slots = table.slots
        rbs = table.rbs
        checked: set = set()

        for key, agent_a in list(slots.items()):
            x, y, slot_mod = key
            next_mod = (slot_mod + 1) % rbs

            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                neighbor_key = (nx, ny, slot_mod)
                agent_b = slots.get(neighbor_key)

                if agent_b is None or agent_b == agent_a:
                    continue

                pair = (min(key, neighbor_key), max(key, neighbor_key))
                if pair in checked:
                    continue
                checked.add(pair)

                # Swap: A at (x,y) moves to (nx,ny) while B does opposite
                a_next = slots.get((nx, ny, next_mod))
                b_next = slots.get((x, y, next_mod))
                if a_next == agent_a and b_next == agent_b:
                    violations.append(
                        f'swap {agent_a}<->{agent_b} '
                        f'between ({x},{y}) and ({nx},{ny}) '
                        f'at slot_mod {slot_mod}->{next_mod}')

        return violations
