"""Host projection of valid VIWnd child operations using guest pointer IDs.

The original red-black set owns its node pool. This model represents its
observable ordering and ownership only. Device/UI methods remain events.
"""
from dataclasses import dataclass, field

# Order of 39 explicit child fields in Game teardown, 0049acc8.
GAME_CHILDREN = (0x69c, *range(0x680, 0x69c, 4), *range(0x6a0, 0x6bc, 4),
                 0x6c0, 0x6bc, *range(0x6c4, 0x714, 4), 0x718, 0x71c)


@dataclass
class WindowTree:
    parent: dict[int, int] = field(default_factory=dict)

    def add(self, owner, child):
        """008c7c38. Repeated inserts of the same pointer are idempotent."""
        if not owner or not child or child == owner or self.parent.get(child, owner) != owner:
            raise ValueError("expected a valid child of one window")
        self.parent[child] = owner

    def children(self, owner):
        return sorted(k for k, v in self.parent.items() if v == owner)

    def remove(self, owner, child):
        """008c7c70. Removal alone has no destructor call."""
        if self.parent.get(child) != owner:
            raise ValueError("expected an attached child")
        del self.parent[child]

    def release_game(self, owner, fields):
        """0049acc8. Report virtual destructor calls in field order."""
        events = []
        for offset in GAME_CHILDREN:
            child = fields.get(offset)
            if child:
                self.remove(owner, child)
                if offset == 0x6f0:
                    events.append(("cleanup", child))
                events.append(("destroy", child, 3))
                fields[offset] = 0
        return events

    def release_base(self, owner):
        """008c7b60. Remaining children go in ascending address order."""
        events = []
        for child in self.children(owner):
            self.remove(owner, child)
            events.append(("destroy", child, 3))
        return events


@dataclass
class Selection:
    """004b8ed0, projected branch and notification behavior."""
    owner: int
    child: int = 0

    def select(self, tree, nested, action, detail, allocation=0):
        events = []
        if action:
            if self.child:
                tree.remove(self.owner, self.child)
                events.append(("destroy", self.child, 3))
                self.child = 0
            events.append(("message", tree.parent[self.owner], self.owner, 0x105, action, detail))
        elif nested:
            if not self.child:
                tree.add(self.owner, allocation)
                self.child = allocation
                events.append(("allocate", 0x430))
            events.append(("refresh", self.child, nested))
        return events
