"""Lap-time tracker: a Kalman filter over all cars of one race.

lap time = track level + car level + car spell + tyre offset + tyre wear * age + dirty air + noise

The track level drifts by `trend` seconds per lap (fuel burn and rubber cannot be told apart
in public data, so they are one number). Track, car and tyre effects are learned together,
which is what separates wear from fuel: cars on tyres of different ages share the same lap.
"""

from dataclasses import dataclass

import numpy as np

from pitwall.data.race import DRY, View

TREND, OFFSET, WEAR, DIRTY = 1, slice(2, 7), slice(7, 12), 12
SHARED = 13  # track level, then the race-wide effects above
EFFECTS = slice(1, SHARED)  # what is carried from race to race
NAMES = ("trend", "offset_soft", "offset_medium", "offset_hard", "offset_inter", "offset_wet",
         "wear_soft", "wear_medium", "wear_hard", "wear_inter", "wear_wet", "dirty_air")
DIRTY_GAP = 1.5  # seconds behind the car ahead; cars this close lose downforce

# Weak prior used to measure one race on its own (seconds, seconds per lap).
WIDE_MEAN = np.array([-0.03, -0.4, 0.0, 0.4, 0.0, 0.0, 0.08, 0.06, 0.04, 0.05, 0.05, 0.2])
WIDE_SD = np.array([0.1, 1.0, 0.01, 1.0, 5.0, 5.0, 0.15, 0.15, 0.15, 0.3, 0.3, 0.5])


@dataclass(frozen=True)
class Noise:
    """Standard deviations in seconds; fitted on past seasons."""

    lap: float = 0.35
    track_step: float = 0.05
    car_step: float = 0.08
    shared_lap: float = 0.15  # one lap being slow for everybody, for example wind
    spell: float = 0.15  # passing change in a car's pace: traffic, engine mode, management
    wet_step: float = 1.0
    fade: float = 0.8  # share of such a spell left after one lap


@dataclass
class Tracked:
    """Filter state after the laps known in a view."""

    mean: np.ndarray
    cov: np.ndarray
    noise: Noise
    scale: float  # observed noise relative to the expected noise in this race
    lap: int
    evidence: float = 0.0  # log likelihood of the laps, for fitting the noise

    def design(self, row: int, compound: int, age: float, dirty: float) -> np.ndarray:
        x = np.zeros(len(self.mean))
        x[0] = 1.0
        if compound >= 0:
            x[OFFSET.start + compound] = 1.0
            x[WEAR.start + compound] = age
        else:  # tyre not known: the average slick
            x[OFFSET.start:OFFSET.start + DRY] = 1 / DRY
            x[WEAR.start:WEAR.start + DRY] = age / DRY
        x[DIRTY] = dirty
        x[SHARED + row] = 1.0
        x[(SHARED + len(x)) // 2 + row] = 1.0
        return x

    def levels(self) -> np.ndarray:
        """Lasting pace of every car, without spells and tyres."""
        return self.mean[SHARED:(SHARED + len(self.mean)) // 2]

    def lap_time(self, row: int, compound: int, age: float, ahead: int,
                 dirty: float = 0.0) -> tuple[float, float]:
        """Mean and standard deviation of a green lap `ahead` laps from now.

        `ahead` is zero or negative for a lapped car: the leader has already run that lap. The
        uncertainty grows with the distance either way.
        """
        x = self.design(row, compound, age, dirty)
        x[TREND] = ahead
        distance = abs(ahead)
        kept = self.noise.fade ** distance
        x[(SHARED + len(x)) // 2 + row] = kept
        steps = self.noise.spell ** 2 * (1 - kept ** 2) / (1 - self.noise.fade ** 2)
        steps += distance * (self.noise.track_step ** 2 + self.noise.car_step ** 2)
        variance = x @ self.cov @ x + steps + self.noise.lap ** 2 + self.noise.shared_lap ** 2
        return float(x @ self.mean), float(np.sqrt(variance) * self.scale)


def dirty_air(view: View) -> np.ndarray:
    """1 where a car started the lap within DIRTY_GAP of the car ahead."""
    return (view.gap_ahead < DIRTY_GAP).astype(float)


def track(view: View, prior_mean: np.ndarray, prior_cov: np.ndarray, noise: Noise,
          cars_prior: tuple[np.ndarray, np.ndarray] | None = None) -> Tracked:
    """Run the filter over every clean lap known in the view.

    `cars_prior` is the expected pace of each car and its variance; without it all are equal.
    """
    cars = len(view.done)
    size = SHARED + 2 * cars
    levels, spells = range(SHARED, SHARED + cars), slice(SHARED + cars, size)
    mean, cov = np.zeros(size), np.zeros((size, size))
    clean = view.clean
    first = np.nanmedian(np.where(clean, view.lap_time, np.nan)) if clean.any() else 90.0
    mean[0], cov[0, 0] = first, 25.0
    mean[EFFECTS] = prior_mean
    cov[EFFECTS, EFFECTS] = prior_cov
    cov[levels, levels] = 1.0
    if cars_prior is not None:
        mean[SHARED:SHARED + cars], cov[levels, levels] = cars_prior
    cov[range(size)[spells], range(size)[spells]] = noise.spell ** 2 / (1 - noise.fade ** 2)
    dirty = dirty_air(view)
    base = Tracked(mean, cov, noise, 1.0, 0)
    evidence = 0.0
    surprise, count = 30.0, 30.0  # prior weight for the noise scale, in laps
    last = int(view.done.max())
    for lap in range(1, last + 1):
        mean[0] += mean[TREND]
        cov[0] += cov[TREND]
        cov[:, 0] += cov[:, TREND]
        rows = np.flatnonzero(clean[:, lap])
        wet = (view.compound[:, lap] >= DRY).any()
        cov[0, 0] += (noise.wet_step if wet else noise.track_step) ** 2
        cov[levels, levels] += noise.car_step ** 2
        mean[spells] *= noise.fade
        cov[spells] *= noise.fade
        cov[:, spells] *= noise.fade
        cov[range(size)[spells], range(size)[spells]] += noise.spell ** 2
        if not len(rows):
            continue
        x = np.array([base.design(r, view.compound[r, lap], view.age[r, lap], dirty[r, lap])
                      for r in rows])
        error = view.lap_time[rows, lap] - x @ mean
        cross = cov @ x.T
        inner = x @ cross + noise.shared_lap ** 2
        spread = np.sqrt(np.diag(inner) + noise.lap ** 2)
        ratio = np.abs(error) / spread
        noisy = noise.lap ** 2 * np.maximum(1.0, ratio / 2.5) ** 2  # soften outliers
        surprise += np.minimum(ratio, 3.0) @ np.minimum(ratio, 3.0)
        count += len(rows)
        evidence -= np.sum(np.log(spread) + np.minimum(ratio, 4.0) ** 2 / 2)
        gain = np.linalg.solve(inner + np.diag(noisy), cross.T).T
        mean += gain @ error
        cov -= gain @ cross.T
        cov[:] = (cov + cov.T) / 2
    return Tracked(mean, cov, noise, float(np.sqrt(surprise / count)), last, evidence)


def measure(view: View, noise: Noise) -> Tracked:
    """What one finished race says on its own, on a weak prior."""
    return track(view, WIDE_MEAN, np.diag(WIDE_SD ** 2), noise)
