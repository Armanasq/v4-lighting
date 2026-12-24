"""How the front of a wave travels: the service says when it gets to a light, and the window draws it on its way."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Front:
    speed: float           # mm/s
    reach: float | None    # mm, None: as far as there is anything
    slows: bool = False    # it comes ever closer to its reach

    def arrives(self, distance):
        """Seconds until it is this many mm away, None if it never is."""
        if self.reach is not None and distance >= self.reach:
            return None
        return -math.log(1 - distance / self.reach) * self.reach / self.speed if self.slows else distance / self.speed

    def radius(self, age):
        """How far it is after so many seconds, None once it is gone."""
        if self.slows:
            return self.reach * (1 - math.exp(-self.speed * age / self.reach)) if age < 3 * self.reach / self.speed else None
        return self.speed * age if self.reach is None or self.speed * age < self.reach else None
