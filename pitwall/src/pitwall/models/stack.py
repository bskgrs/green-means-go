"""Who will be ahead, from all variables and what the single models say. Learns after every race.

Step one: gradient-boosted trees per horizon, fitted from nothing on all earlier races, each race
counting one. What the single models said about an old race was said before that race, so the
trees learn how far to trust them from honest forecasts only. They also read who of the two is
likely to stop first (`PitStates`), which looks at each horizon on its own.

Step two: the live places tell of passes since the cars crossed the line. One coefficient per
horizon moves the chance when the car behind has already got past. Races without a live feed
keep the answer of step one.
"""

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from pitwall.forecast import AHEAD, PAIR_HORIZONS, PASSED, ROWS, Forecast
from pitwall.models.pit_states import PitStates

MEMBERS = ("simulator", "sequence", "tyre_logistic")  # averaged while there are too few races
READER = "pair_network"  # read by the trees only; has no forecast before its first training
SEEDS = (0, 1, 2)
TREES = {"max_depth": 3, "learning_rate": 0.03, "max_iter": 150, "min_samples_leaf": 80,
         "l2_regularization": 20, "max_features": 0.3, "early_stopping": False}
FIRST_RACES = 10  # before that the plain average of the members
FIRST_LIVE_RACES = 8  # with a live feed, before step two starts
SHRINK = 2.0  # penalty on the squared coefficient of step two
THREADS = 4


@dataclass
class Stack:
    x: list[np.ndarray] = field(default_factory=list)  # per race [question, horizon, variable]
    y: list[np.ndarray] = field(default_factory=list)  # per race [question, horizon]
    trees: list[list[HistGradientBoostingClassifier]] | None = None  # per horizon and seed
    # Per race with a live feed: what step one said before it, who had got past, the answers.
    live: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = field(default_factory=list)
    shift: np.ndarray | None = None  # [horizon] on the logit when the car behind got past
    states: PitStates | None = field(default_factory=lambda: PitStates(TREES, SEEDS))
    reader: bool = True  # False, or no `states`: the trees do without these columns

    def learn(self, described: Forecast, said: dict[str, Forecast], truth: np.ndarray,
              who_stopped: np.ndarray) -> None:
        x = self._inputs(described[ROWS], said)  # before anything of this race is learned
        if self.states:
            self.states.learn(_plain(described[ROWS], said), truth, who_stopped)
        if not len(truth):
            return
        passed = described[PASSED]
        if np.isfinite(passed).any():
            self.live.append((self._first(x, said), np.nan_to_num(passed), truth))
            self.shift = None
        self.x.append(x)
        self.y.append(truth)
        self.trees = None

    def ahead(self, described: Forecast, said: dict[str, Forecast]) -> np.ndarray:
        """Chance that the car in front still is, [question, horizon]."""
        chance = self._first(self._inputs(described[ROWS], said), said)
        passed = np.nan_to_num(described[PASSED])
        if len(self.live) < FIRST_LIVE_RACES or not passed.any():
            return chance
        if self.shift is None:
            self.shift = np.array([self._shift(h) for h in range(len(PAIR_HORIZONS))])
        return np.where(passed[:, None] > 0, expit(_logit(chance) + self.shift), chance)

    def _inputs(self, rows: np.ndarray, said: dict[str, Forecast]) -> np.ndarray:
        """[question, horizon, variable]. The order of the columns matters: each tree looks at a
        random part of them."""
        plain = _plain(rows, said)
        same = np.column_stack([rows, *([said[READER][AHEAD]] if self.reader else []),
                                plain[:, rows.shape[1]:]])
        each = np.repeat(same[:, None], len(PAIR_HORIZONS), 1)
        if not self.states:
            return each
        with threadpool_limits(THREADS, "openmp"):
            return np.concatenate([each, self.states.inputs(plain)], 2)

    def _first(self, x: np.ndarray, said: dict[str, Forecast]) -> np.ndarray:
        if len(self.x) < FIRST_RACES or not len(x):
            return np.mean([said[name][AHEAD] for name in MEMBERS], axis=0)
        with threadpool_limits(THREADS, "openmp"):
            if self.trees is None:
                self.trees = [self._fit(h) for h in range(len(PAIR_HORIZONS))]
            return np.column_stack([
                np.mean([tree.predict_proba(x[:, h])[:, 1] for tree in trees], axis=0)
                for h, trees in enumerate(self.trees)])

    def _say(self) -> np.ndarray:
        """[race] How much each race learned from counts."""
        return np.ones(len(self.y))

    def _fit(self, horizon: int) -> list[HistGradientBoostingClassifier]:
        known, weight = _known([truth[:, horizon] for truth in self.y], self._say())
        x = np.concatenate([x[k, horizon] for x, k in zip(self.x, known, strict=True)])
        y = np.concatenate([a[k, horizon] for a, k in zip(self.y, known, strict=True)]) > 0
        return [HistGradientBoostingClassifier(random_state=seed, **TREES).fit(
            x, y, sample_weight=weight) for seed in SEEDS]

    def _shift(self, horizon: int) -> float:
        known, weight = _known([truth[:, horizon] for _, _, truth in self.live],
                               np.ones(len(self.live)))
        start, past, y = (np.concatenate([part[k] for part, k in zip(parts, known, strict=True)])
                          for parts in ([_logit(c[:, horizon]) for c, _, _ in self.live],
                                        [p for _, p, _ in self.live],
                                        [t[:, horizon] for _, _, t in self.live]))

        def loss(b: np.ndarray) -> tuple[float, np.ndarray]:
            score = start + b[0] * past
            slope = (weight * (expit(score) - y)) @ past + 2 * SHRINK * b[0]
            return (weight * (np.logaddexp(0, score) - y * score)).sum() + SHRINK * b[0] ** 2, \
                np.array([slope])

        return float(minimize(loss, np.zeros(1), jac=True, method="L-BFGS-B").x[0])


def _known(answers: list[np.ndarray], say: np.ndarray) -> tuple[list[np.ndarray], np.ndarray]:
    """Which answers count, and weights with mean one that give every race its say."""
    known = [np.isfinite(a) & (s > 0) for a, s in zip(answers, say, strict=True)]
    weight = np.concatenate([np.full(k.sum(), s / max(k.sum(), 1))
                             for k, s in zip(known, say, strict=True)])
    return known, weight / weight.mean()


def _logit(chance: np.ndarray) -> np.ndarray:
    return logit(np.clip(chance, 0.002, 0.998))


def _plain(rows: np.ndarray, said: dict[str, Forecast]) -> np.ndarray:
    return np.column_stack([rows, *(said[name][AHEAD][:, h] for h in range(len(PAIR_HORIZONS))
                                    for name in MEMBERS)])
