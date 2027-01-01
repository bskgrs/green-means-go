"""Network over everything known about two neighbours: who will be ahead.

Reads the variables of the pair and both cars' last laps. Learns from every lap of every finished
race, neighbours up to five seconds apart, from nothing every few races. Needs the optional
`torch`; only the variables stay from a race, so it can learn again without reading it anew.
"""

import numpy as np

from pitwall.data.store import Weekend
from pitwall.exam.questions import pair_sheet
from pitwall.features import Describer, pair_row
from pitwall.forecast import (
    AHEAD,
    GAP,
    LEVELS,
    PAIR_HORIZONS,
    Forecast,
    Moment,
    Paper,
    register,
)
from pitwall.models.form import Form
from pitwall.models.sequence import HISTORY, TOKEN, features
from pitwall.sim.engine import Racing

try:
    import torch
    from torch import nn
except ImportError:  # pragma: no cover - exercised by the clean-clone check
    torch = None

GROUPS, MEMBERS, WIDE, HIDDEN = 3, 8, 128, 48  # groups train apart, members of one together
STEPS, BATCH, RATE, DECAY, DROP = 1200, 1024, 1e-3, 0.05, 0.3
FIRST_RACES, EVERY = 19, 4  # races before the first training, and between trainings
REACH = 5.0  # seconds between neighbours it learns from
LEARNED = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)  # levels of the gap, learned beside the order
GAP_SHARE = 0.3  # of the loss


class Scale:
    """Centre and spread of the variables in the training races, and a flag for missing ones."""

    def __init__(self, rows: np.ndarray) -> None:
        known = np.isfinite(rows)
        # A variable no race has had yet stands at zero.
        self.middle = np.nanmedian(np.where(known.any(0), rows, 0.0), 0)
        self.spread = np.where(known, rows, self.middle).std(0) + 1e-6
        self.flagged = known.mean(0) < 0.98

    def __call__(self, rows: np.ndarray) -> np.ndarray:
        known = np.isfinite(rows)
        value = np.clip((np.where(known, rows, self.middle) - self.middle) / self.spread, -4, 4)
        return np.concatenate([value, ~known[:, self.flagged]], 1).astype(np.float32)


if torch is not None:

    class Linear(nn.Module):
        """One independent layer per member, computed together."""

        def __init__(self, inputs: int, outputs: int) -> None:
            super().__init__()
            bound = inputs ** -0.5
            self.weight = nn.Parameter(
                torch.empty(MEMBERS, inputs, outputs).uniform_(-bound, bound))
            self.bias = nn.Parameter(torch.zeros(MEMBERS, 1, outputs))

        def forward(self, x):
            return torch.baddbmm(self.bias, x, self.weight)

    def _read(tokens, enter, enter_bias, recur, recur_bias):
        """Gated recurrent unit over the laps; a function of its own so it compiles once."""
        entered = torch.baddbmm(enter_bias, tokens, enter).reshape(MEMBERS, -1, HISTORY,
                                                                   3 * HIDDEN)
        state = torch.zeros_like(entered[:, :, 0, :HIDDEN])
        for lap in range(HISTORY):
            update, reset, new = entered[:, :, lap].chunk(3, -1)
            old_update, old_reset, old_new = torch.baddbmm(recur_bias, state, recur).chunk(3, -1)
            gate = torch.sigmoid(update + old_update)
            fresh = torch.tanh(new + torch.sigmoid(reset + old_reset) * old_new)
            state = gate * state + (1 - gate) * fresh
        return state

    _read_compiled = torch.compile(_read)

    class Ensemble(nn.Module):
        def __init__(self, width: int) -> None:
            super().__init__()
            self.enter, self.recur = Linear(TOKEN, 3 * HIDDEN), Linear(HIDDEN, 3 * HIDDEN)
            self.body = nn.Sequential(
                Linear(width + 2 * HIDDEN, WIDE), nn.GELU(), nn.Dropout(DROP),
                Linear(WIDE, WIDE), nn.GELU(), nn.Dropout(DROP),
                Linear(WIDE, len(PAIR_HORIZONS) * (1 + len(LEARNED))))

        def forward(self, rows, tokens):
            """[member, pair, ...] to log odds [.., horizon] and gap levels [.., horizon, level]."""
            read = _read_compiled if self.training and rows.is_cuda else _read
            laps = read(tokens.flatten(1, 3), self.enter.weight, self.enter.bias,
                        self.recur.weight, self.recur.bias)
            both = laps.reshape(*rows.shape[:2], 2 * HIDDEN)
            out = self.body(torch.cat([rows, both], -1))
            count = len(PAIR_HORIZONS)
            return out[..., :count], out[..., count:].reshape(*out.shape[:2], count, -1)

    @register
    class PairNetwork:
        name = "pair_network"
        kinds = ("pair",)
        batched = True

        def __init__(self) -> None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            self.racing, self.form = Racing(), Form()
            self.races: list[dict[str, np.ndarray]] = []
            self.networks: list[Ensemble] = []
            self.scale, self.seen, self.trained_on = None, 0, 0

        @property
        def silent(self) -> bool:
            return not self.networks

        def fit(self, weekends: list[Weekend]) -> None:
            self.racing.fit(weekends)

        def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
            """Every lap of the race, described with what was known before it."""
            asked = papers["pair"].moments
            sheet = pair_sheet(weekend.race, bool(asked and asked[0].hide_stints), every=1,
                               gap=REACH)
            if sheet.moments:
                self.races.append(self._describe(weekend, sheet.moments) | {
                    AHEAD: sheet.answers[AHEAD].astype(np.float32),
                    GAP: sheet.answers[GAP].astype(np.float32)})
            self.racing.update(weekend)
            self.form.update(weekend)
            self.seen += 1
            due = FIRST_RACES if self.silent else self.trained_on + EVERY
            if self.seen >= due and self.races:
                self._train()

        def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
            if self.silent or not moments:
                shape = (len(moments), len(PAIR_HORIZONS))
                return {AHEAD: np.full(shape, np.nan), GAP: np.full((*shape, len(LEVELS)), np.nan)}
            data = self._describe(weekend, moments)
            rows, tokens = (torch.from_numpy(part).to(self.device) for part in
                            (self.scale(data["rows"]), data["tokens"]))
            with torch.no_grad():
                said = [network(rows.expand(MEMBERS, *rows.shape),
                                tokens.expand(MEMBERS, *tokens.shape))
                        for network in self.networks]
                chance = np.mean([torch.sigmoid(score).mean(0).double().cpu().numpy()
                                  for score, _ in said], 0)
                gaps = np.mean([(2 * torch.sinh(gap)).mean(0).double().cpu().numpy()
                                for _, gap in said], 0)
            gaps = np.sort(gaps, -1)  # members may cross their levels a little
            return {AHEAD: chance, GAP: np.apply_along_axis(
                lambda said: np.interp(LEVELS, LEARNED, said), -1, gaps)}

        def _describe(self, weekend: Weekend, moments: list[Moment]) -> dict[str, np.ndarray]:
            describer = Describer(weekend, self.racing, self.form)
            rows = [pair_row(describer.at(m.view), m.view, m.row, m.behind, m.lap)
                    for m in moments]
            return {"rows": np.array(rows, dtype=np.float32),
                    "tokens": features("pair", moments)["tokens"]}

        def _train(self) -> None:
            self.scale = Scale(np.concatenate([race["rows"] for race in self.races]))
            data = {"rows": self.scale(np.concatenate([race["rows"] for race in self.races]))} | {
                key: np.concatenate([race[key] for race in self.races])
                for key in ("tokens", AHEAD, GAP)}
            data = {key: torch.from_numpy(part).to(self.device) for key, part in data.items()}
            edges = np.cumsum(np.concatenate([np.full(len(race["rows"]), 1 / len(race["rows"]))
                                              for race in self.races]))
            edges /= edges[-1]
            self.networks = [self._group(data, edges, 1000 * group + self.seen)
                             for group in range(GROUPS)]
            self.trained_on = self.seen

        def _group(self, data: dict, edges: np.ndarray, seed: int) -> Ensemble:
            torch.manual_seed(seed)
            rng = np.random.default_rng(seed)
            levels = torch.tensor(LEARNED, device=self.device)
            network = Ensemble(data["rows"].shape[1]).to(self.device).train()
            tune = torch.optim.AdamW(network.parameters(), RATE, weight_decay=DECAY)
            plan = torch.optim.lr_scheduler.OneCycleLR(tune, RATE, total_steps=STEPS)
            for _ in range(STEPS):
                drawn = np.searchsorted(edges, rng.random((MEMBERS, BATCH)))
                pick = torch.from_numpy(drawn.clip(0, len(edges) - 1)).to(self.device)
                score, gaps = network(data["rows"][pick], data["tokens"][pick])
                truth, apart = data[AHEAD][pick], data[GAP][pick]
                known = torch.isfinite(truth)
                order = nn.functional.binary_cross_entropy_with_logits(
                    score, torch.nan_to_num(truth), reduction="none")
                miss = torch.asinh(torch.nan_to_num(apart) / 2)[..., None] - gaps
                pinball = torch.maximum(levels * miss, (levels - 1) * miss).mean(-1)
                # Times the members: each trains as if it were alone.
                loss = MEMBERS * ((order + GAP_SHARE * pinball) * known).sum() / known.sum()
                tune.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(network.parameters(), 2.0)
                tune.step()
                plan.step()
            return network.eval()
