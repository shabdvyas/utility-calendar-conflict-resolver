"""Detect calendar clashes and propose the least-disruptive fixes."""
from dataclasses import dataclass


def to_minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def to_hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@dataclass
class Event:
    title: str
    start: str
    end: str
    priority: int = 1        # higher = harder to move
    flexible: bool = True

    @property
    def start_min(self):
        return to_minutes(self.start)

    @property
    def end_min(self):
        return to_minutes(self.end)

    @property
    def duration(self):
        return self.end_min - self.start_min

    def overlaps(self, other):
        return self.start_min < other.end_min and other.start_min < self.end_min

    def overlap_minutes(self, other):
        return max(0, min(self.end_min, other.end_min)
                   - max(self.start_min, other.start_min))


class ConflictResolver:
    def __init__(self, events, day_start="08:00", day_end="20:00"):
        self.events = sorted(events, key=lambda e: e.start_min)
        self.day_start = to_minutes(day_start)
        self.day_end = to_minutes(day_end)
        for e in self.events:
            if e.end_min <= e.start_min:
                raise ValueError(f"{e.title}: end must be after start")

    def conflicts(self):
        pairs = []
        for i, a in enumerate(self.events):
            for b in self.events[i + 1:]:
                if a.overlaps(b):
                    pairs.append((a, b, a.overlap_minutes(b)))
        return pairs

    def free_gaps(self, placed=None):
        busy = sorted((e.start_min, e.end_min) for e in (placed or self.events))
        gaps, cursor = [], self.day_start
        for start, end in busy:
            if start > cursor:
                gaps.append((cursor, start))
            cursor = max(cursor, end)
        if cursor < self.day_end:
            gaps.append((cursor, self.day_end))
        return gaps

    def resolve(self):
        """Keep high-priority/fixed events; move flexible losers to gaps.

        Returns (final_events, moves) where moves lists (title, old, new).
        """
        ordered = sorted(self.events,
                         key=lambda e: (e.flexible, -e.priority, e.start_min))
        placed, displaced = [], []
        for event in ordered:
            if any(event.overlaps(p) for p in placed):
                displaced.append(event)
            else:
                placed.append(event)
        moves = []
        for event in sorted(displaced, key=lambda e: -e.priority):
            slot = self._find_slot(event, placed)
            if slot is None:
                moves.append((event.title, event.start, "NO SLOT - needs another day"))
                continue
            moved = Event(event.title, to_hhmm(slot),
                          to_hhmm(slot + event.duration),
                          event.priority, event.flexible)
            placed.append(moved)
            moves.append((event.title, f"{event.start}-{event.end}",
                          f"{moved.start}-{moved.end}"))
        return sorted(placed, key=lambda e: e.start_min), moves

    def _find_slot(self, event, placed):
        """Earliest gap that fits, preferring slots near the original time."""
        best = None
        for gap_start, gap_end in self.free_gaps(placed):
            if gap_end - gap_start >= event.duration:
                candidate = max(gap_start, min(event.start_min,
                                               gap_end - event.duration))
                distance = abs(candidate - event.start_min)
                if best is None or distance < best[1]:
                    best = (candidate, distance)
        return best[0] if best else None

    def busy_minutes(self):
        merged, total = [], 0
        for start, end in sorted((e.start_min, e.end_min) for e in self.events):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        return sum(end - start for start, end in merged)


def demo():
    events = [
        Event("School assembly", "09:00", "10:00", priority=5, flexible=False),
        Event("Maths class", "09:30", "10:30", priority=4),
        Event("Project work", "10:00", "12:00", priority=2),
        Event("Advisor call", "11:00", "11:30", priority=5, flexible=False),
        Event("Lunch", "13:00", "13:45", priority=3),
        Event("Coding practice", "14:00", "16:00", priority=2),
    ]
    resolver = ConflictResolver(events)
    print("Conflicts:")
    for a, b, minutes in resolver.conflicts():
        print(f"  {a.title} x {b.title}: {minutes} min overlap")
    print("Total busy minutes (merged):", resolver.busy_minutes())
    final, moves = resolver.resolve()
    print("\nMoves proposed:")
    for title, old, new in moves:
        print(f"  {title}: {old} -> {new}")
    print("\nResolved schedule:")
    for e in final:
        print(f"  {e.start}-{e.end}  {e.title}")


if __name__ == "__main__":
    demo()
