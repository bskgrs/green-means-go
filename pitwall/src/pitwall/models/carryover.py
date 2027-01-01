"""How much of a race-level number carries over to the next race.

value(race) = overall + season + circuit + race-specific, each with its own spread.
The spreads are estimated from finished races, so a new season starts at the overall mean
with the season spread as extra uncertainty and narrows as its races come in.
"""

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize


@dataclass
class Carryover:
    default: float
    default_sd: float
    values: list[float] = field(default_factory=list)
    variances: list[float] = field(default_factory=list)
    seasons: list[int] = field(default_factory=list)
    circuits: list[str] = field(default_factory=list)
    spreads: np.ndarray | None = None  # season, circuit, race

    def add(self, value: float, variance: float, season: int, circuit: str) -> None:
        if np.isfinite(value) and variance < 0.8 * self.default_sd ** 2:
            self.values.append(value)
            self.variances.append(variance)
            self.seasons.append(season)
            self.circuits.append(circuit)
            if self.spreads is None:
                self.refit()  # until there are enough races for a first estimate

    def _covariance(self, spreads: np.ndarray) -> np.ndarray:
        season, circuit, race = spreads ** 2
        s, c = np.array(self.seasons), np.array(self.circuits)
        return (season * (s[:, None] == s) + circuit * (c[:, None] == c)
                + np.diag(race + np.array(self.variances)))

    def refit(self) -> None:
        """Re-estimate the spreads by restricted maximum likelihood with a weak penalty."""
        if len(self.values) < 6:
            self.spreads = None
            return
        y = np.array(self.values)
        unit = self.default_sd

        def loss(log: np.ndarray) -> float:
            cov = self._covariance(unit * np.exp(log))
            _, logdet = np.linalg.slogdet(cov)
            inverse = np.linalg.inv(cov)
            weight = inverse.sum()
            centre = inverse.sum(0) @ y / weight
            error = y - centre
            return (logdet + np.log(weight) + error @ inverse @ error
                    + 0.1 * ((log + 1.5) ** 2).sum())

        found = minimize(loss, np.full(3, -1.5), method="Nelder-Mead",
                         options={"maxiter": 200, "xatol": 0.05, "fatol": 0.05})
        self.spreads = unit * np.exp(found.x)

    def predict(self, season: int, circuit: str) -> tuple[float, float]:
        """Mean and variance for a race that has not been run."""
        if self.spreads is None:
            if not self.values:
                return self.default, self.default_sd ** 2
            weight = 1 / self.default_sd ** 2
            pull = 1 / (np.array(self.variances) + self.default_sd ** 2 / 4)
            total = weight + pull.sum()
            return ((self.default * weight + pull @ np.array(self.values)) / total,
                    self.default_sd ** 2 / 2)
        inverse = np.linalg.inv(self._covariance(self.spreads))
        y, one = np.array(self.values), np.ones(len(self.values))
        s2, c2, r2 = self.spreads ** 2
        link = s2 * (np.array(self.seasons) == season) + c2 * (np.array(self.circuits) == circuit)
        weight = one @ inverse @ one
        centre = one @ inverse @ y / weight
        mean = centre + link @ inverse @ (y - centre)
        slack = 1 - link @ inverse @ one
        return float(mean), float(s2 + c2 + r2 - link @ inverse @ link + slack ** 2 / weight)
