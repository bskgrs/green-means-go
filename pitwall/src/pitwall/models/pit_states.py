"""Will one of two neighbours stop, which one first, and who is ahead in each of those cases.

Trees for the five cases and trees for the order given the case, learned together from nothing
every few races. What they say is read by `Stack`; on its own it is no forecast of the engine.
"""

from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from pitwall.forecast import PAIR_HORIZONS

CASES = 5  # nobody, only the front car, only the car behind, front car first, car behind first
WIDTH = 2 * CASES + 1  # chance of each case, chance to stay ahead in each, both together
FIRST_RACES, EVERY = 19, 2  # races before the first training, and between trainings


@dataclass
class PitStates:
    tree: dict  # size of a tree
    seeds: tuple[int, ...]
    x: list[np.ndarray] = field(default_factory=list)  # per race [question, variable]
    y: list[np.ndarray] = field(default_factory=list)  # per race [question, horizon]
    case: list[np.ndarray] = field(default_factory=list)  # per race [question, horizon]
    seen: int = 0
    trained_on: int = 0
    fitted: list[tuple[list, list]] | None = None  # per horizon: cases, order given the case

    def learn(self, x: np.ndarray, truth: np.ndarray, case: np.ndarray) -> None:
        self.seen += 1
        if len(truth):
            self.x.append(x)
            self.y.append(truth)
            self.case.append(case)

    def inputs(self, x: np.ndarray) -> np.ndarray:
        """[question, horizon, WIDTH]; nan while there are too few races."""
        found = np.full((len(x), len(PAIR_HORIZONS), WIDTH), np.nan)
        due = FIRST_RACES if self.fitted is None else self.trained_on + EVERY
        if self.seen >= due and self.x:
            self.fitted = [self._fit(h) for h in range(len(PAIR_HORIZONS))]
            self.trained_on = self.seen
        if self.fitted is None or not len(x):
            return found
        for h, (cases, orders) in enumerate(self.fitted):
            chance = np.zeros((len(x), CASES))
            for model in cases:
                chance[:, model.classes_.astype(int)] += model.predict_proba(x) / len(cases)
            ahead = np.column_stack([np.mean([model.predict_proba(np.column_stack(
                [x, np.full(len(x), case)]))[:, 1] for model in orders], axis=0)
                for case in range(CASES)])
            found[:, h] = np.column_stack([chance, ahead, (chance * ahead).sum(1)])
        return found

    def _fit(self, horizon: int) -> tuple[list, list]:
        known = [np.isfinite(y[:, horizon]) for y in self.y]
        weight = np.concatenate([np.full(k.sum(), 1 / max(k.sum(), 1)) for k in known])
        x, y, case = (np.concatenate([part[k] for part, k in zip(parts, known, strict=True)])
                      for parts in (self.x, [y[:, horizon] for y in self.y],
                                    [c[:, horizon] for c in self.case]))

        def trees(inputs: np.ndarray, answer: np.ndarray) -> list:
            return [HistGradientBoostingClassifier(random_state=seed, **self.tree).fit(
                inputs, answer, sample_weight=weight / weight.mean()) for seed in self.seeds]

        return trees(x, case), trees(np.column_stack([x, case]), y > 0)
