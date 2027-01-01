"""Small recurrent network ensemble over each car's recent laps. Uses a GPU when there is one.

Needs the optional `torch` dependency; without it the engine runs on the other models.
"""

import numpy as np

from pitwall.data.race import DRY, GREEN, SC, VSC
from pitwall.data.store import Weekend
from pitwall.exam.questions import pair_sheet
from pitwall.forecast import (
    AHEAD,
    GAP,
    KINDS,
    LEVELS,
    PACE,
    PACE_ANY,
    PACE_HORIZONS,
    PAIR_HORIZONS,
    Forecast,
    Moment,
    Paper,
    register,
)
from pitwall.models.simple import recent_clean

try:
    import torch
    from torch import nn
except ImportError:  # pragma: no cover - exercised by the clean-clone check
    torch = None

HISTORY = 12  # laps per car
TOKEN, STATIC = 17, 14
HIDDEN = 64
MEMBERS = 4
BATCH = 1024
FIRST_STEPS, UPDATE_STEPS = 250, 80  # training steps after the first and every later race
REPLAY = 0.5  # share of update batches drawn from older races
HALF_LIFE = 40.0  # races, weight of old races in full training


def _tokens(moment: Moment, row: int, reference: float) -> np.ndarray:
    """The car's last laps, oldest first; the final flag marks laps that exist."""
    view, lap = moment.view, moment.lap
    out = np.zeros((HISTORY, TOKEN), dtype=np.float32)
    laps = np.arange(max(1, lap - HISTORY + 1), lap + 1)
    here = out[HISTORY - len(laps):]
    times = view.lap_time[row, laps]
    here[:, 0] = np.clip(np.nan_to_num(times - reference), -5, 15)
    here[:, 1] = np.isfinite(times)
    here[:, 2] = view.clean[row, laps]
    here[:, 3] = view.inlap[row, laps]
    here[:, 4] = view.outlap[row, laps]
    status = view.lap_status[row, laps]
    here[:, 5], here[:, 6] = status == VSC, status >= SC
    tyre = view.compound[row, laps]
    for kind in range(-1, DRY + 1):
        here[:, 8 + kind] = (tyre == kind) if kind < DRY else (tyre >= DRY)
    here[:, 12] = np.nan_to_num(view.age[row, laps]) / 20
    gap = np.minimum(view.gap_ahead[row, laps], 60.0)
    here[:, 13] = np.log1p(np.maximum(gap, 0))
    here[:, 14] = gap < 1.5
    here[:, 15] = view.changed[row, laps]
    here[:, 16] = 1.0
    return out


def _situation(moment: Moment, row: int) -> np.ndarray:
    view, lap, race = moment.view, moment.lap, moment.race
    following = min(lap + 1, view.compound.shape[1] - 1)
    used = {int(t) for t in view.compound[row, 1:following + 1] if t >= 0}
    tyre = view.compound[row, following]
    left = race.meta.laps - lap
    latest = view.cross[:, lap]
    behind = latest[latest > latest[row]]
    ahead = latest[latest < latest[row]]
    return np.array([
        left / 50, lap / race.meta.laps, view.status == GREEN, view.status == VSC,
        view.status >= SC, view.wet, len(used) >= 2, view.changed[row, 2:following + 1].sum() / 2,
        tyre == 0, tyre == 1, tyre == 2,
        np.nan_to_num(view.age[row, following]) / 20,
        np.log1p(behind.min() - latest[row]) if len(behind) else 5.0,
        np.log1p(latest[row] - ahead.max()) if len(ahead) else 5.0,
    ], dtype=np.float32)


def features(kind: str, moments: list[Moment]) -> dict[str, np.ndarray]:
    """Network inputs. `base` is what the network's answer is measured from."""
    cars = [(m.row,) if kind == "car" else (m.row, m.behind) for m in moments]
    base = np.zeros(len(moments), dtype=np.float32)
    tokens = np.zeros((len(moments), 2, HISTORY, TOKEN), dtype=np.float32)
    static = np.zeros((len(moments), 2, STATIC), dtype=np.float32)
    for i, (m, rows) in enumerate(zip(moments, cars, strict=True)):
        last = recent_clean(m, 1)
        reference = last[0] if len(last) else 90.0
        base[i] = reference if kind == "car" else (m.view.cross[m.behind, m.lap]
                                                   - m.view.cross[m.row, m.lap])
        for j, row in enumerate(rows):
            tokens[i, j] = _tokens(m, row, reference)
            static[i, j] = _situation(m, row)
    return {"tokens": tokens, "static": static, "base": base}


def _squash(x):
    return torch.asinh(x / 2)


if torch is not None:

    class Linear(nn.Module):
        """One independent linear layer per ensemble member, computed together."""

        def __init__(self, inputs: int, outputs: int) -> None:
            super().__init__()
            bound = inputs ** -0.5
            self.weight = nn.Parameter(torch.empty(MEMBERS, inputs, outputs).uniform_(-bound,
                                                                                      bound))
            self.bias = nn.Parameter(torch.zeros(MEMBERS, 1, outputs))

        def forward(self, x):
            return torch.baddbmm(self.bias, x, self.weight)

    class Ensemble(nn.Module):
        """MEMBERS separate networks: a gated recurrent encoder per car and one head per kind."""

        def __init__(self) -> None:
            super().__init__()
            self.enter, self.recur = Linear(TOKEN, 3 * HIDDEN), Linear(HIDDEN, 3 * HIDDEN)
            width = 2 * (HIDDEN + STATIC) + 1
            sizes = {"car": 2 * len(PACE_HORIZONS) * len(LEVELS),
                     "pair": len(PAIR_HORIZONS) * (1 + len(LEVELS))}
            self.heads = nn.ModuleDict({
                kind: nn.Sequential(Linear(width, 128), nn.GELU(), nn.Dropout(0.1),
                                    Linear(128, 128), nn.GELU(), Linear(128, size))
                for kind, size in sizes.items()})

        def _encode(self, tokens):
            """Gated recurrent unit over [member, sequence, lap, token]."""
            entered = self.enter(tokens.flatten(1, 2)).reshape(*tokens.shape[:3], 3 * HIDDEN)
            state = torch.zeros(*tokens.shape[:2], HIDDEN, device=tokens.device)
            for lap in range(HISTORY):
                update, reset, new = entered[:, :, lap].chunk(3, -1)
                old_update, old_reset, old_new = self.recur(state).chunk(3, -1)
                gate = torch.sigmoid(update + old_update)
                fresh = torch.tanh(new + torch.sigmoid(reset + old_reset) * old_new)
                state = gate * state + (1 - gate) * fresh
            return state

        def forward(self, kind: str, tokens, static, base):
            """Inputs are [member, moment, ...]; every member may get its own moments."""
            members, n = tokens.shape[:2]
            encoded = self._encode(tokens.flatten(1, 2)).reshape(members, n, 2 * HIDDEN)
            gap = base if kind == "pair" else torch.zeros_like(base)
            joined = torch.cat([encoded, static.flatten(2), gap[..., None] / 3], -1)
            out = self.heads[kind](joined)
            if kind == "car":
                return None, _ordered(out.reshape(members, n, -1, len(LEVELS)))
            count = len(PAIR_HORIZONS)
            return out[..., :count], _ordered(out[..., count:].reshape(members, n, count, -1))

    def _ordered(raw):
        """Quantiles that cannot cross: a median and positive steps to either side."""
        middle = len(LEVELS) // 2
        steps = nn.functional.softplus(raw) * 0.1
        down = torch.flip(torch.cumsum(torch.flip(steps[..., :middle], (-1,)), -1), (-1,))
        up = torch.cumsum(steps[..., middle + 1:], -1)
        centre = raw[..., middle:middle + 1]
        return torch.cat([centre - down, centre, centre + up], -1)

    @register
    class Sequence:
        name = "sequence"
        kinds = ("car", "pair")
        batched = True

        def __init__(self) -> None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            self.levels = torch.tensor(LEVELS, dtype=torch.float32, device=self.device)
            self.data: list[dict[str, dict[str, np.ndarray]]] = []  # per race and kind
            self.seen: dict[str, dict] = {}
            self._create()

        def _create(self) -> None:
            torch.manual_seed(7)
            self.network = Ensemble().to(self.device)
            self.trained = False

        def fit(self, weekends: list[Weekend]) -> None:
            if len(self.data) >= 6:
                self._create()
                steps = min(400 + 30 * len(self.data), 2500)
                self._train(steps, 2e-3, _recency(len(self.data), HALF_LIFE))

        def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
            dense = pair_sheet(weekend.race, papers["pair"].moments[0].hide_stints
                               if papers["pair"].moments else False, every=1, gap=5.0)
            car = papers["car"]
            self.data.append({
                "car": self.seen.pop("car") | {"answers": np.stack(
                    [car.answers[PACE], car.answers[PACE_ANY]], 1)},
                "pair": features("pair", dense.moments) | {"answers": dense.answers[GAP][:, None]},
            })
            weights = _recency(len(self.data), 3.0)
            weights = (1 - REPLAY) * weights + REPLAY * _recency(len(self.data), HALF_LIFE)
            steps, rate = (UPDATE_STEPS, 5e-4) if self.trained else (FIRST_STEPS, 2e-3)
            self._train(steps, rate, weights)

        def _train(self, steps: int, rate: float, race_weights: np.ndarray) -> None:
            rng = np.random.default_rng(len(self.data))
            torch.manual_seed(len(self.data))  # dropout: whatever else ran before in this process
            packs = {kind: self._pack(kind, race_weights) for kind in KINDS}
            self.network.train()
            tune = torch.optim.AdamW(self.network.parameters(), rate, weight_decay=1e-3)
            plan = torch.optim.lr_scheduler.OneCycleLR(tune, rate, total_steps=steps)
            for _ in range(steps):
                loss = sum(self._loss(kind, pack, rng) for kind, pack in packs.items())
                tune.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(self.network.parameters(), 2.0)
                tune.step()
                plan.step()
            self.network.eval()
            self.trained = True

        def _pack(self, kind: str, race_weights: np.ndarray) -> dict:
            parts = [race[kind] for race in self.data]
            keep = race_weights > 1e-3
            parts = [p for p, k in zip(parts, keep, strict=True) if k and len(p["base"])]
            chosen = [w for w, race, k in zip(race_weights, self.data, keep, strict=True)
                      if k and len(race[kind]["base"])]
            chance = np.concatenate([np.full(len(p["base"]), w / len(p["base"]))
                                     for p, w in zip(parts, chosen, strict=True)])
            pack = {key: torch.from_numpy(np.concatenate([p[key] for p in parts])
                                          .astype(np.float32)).to(self.device)
                    for key in ("tokens", "static", "base", "answers")}
            return pack | {"edges": np.cumsum(chance / chance.sum())}

        def _loss(self, kind: str, pack: dict, rng: np.random.Generator):
            size = len(pack["base"])
            drawn = np.searchsorted(pack["edges"], rng.random((MEMBERS, BATCH))).clip(0, size - 1)
            pick = torch.from_numpy(drawn).to(self.device)
            base, truth = pack["base"][pick], pack["answers"][pick]
            ahead, quantiles = self.network(kind, pack["tokens"][pick], pack["static"][pick], base)
            truth = truth.flatten(2)
            known = torch.isfinite(truth)
            target = _squash(torch.nan_to_num(truth - base[..., None]))
            miss = target[..., None] - quantiles
            pinball = torch.maximum(self.levels * miss, (self.levels - 1) * miss).mean(-1)
            # Summed over members, so each one trains as if it were alone.
            loss = MEMBERS * (pinball * known).sum() / known.sum().clamp(min=1)
            if ahead is not None:
                order = nn.functional.binary_cross_entropy_with_logits(
                    ahead, (torch.nan_to_num(truth) > 0).float(), reduction="none")
                loss = loss + MEMBERS * (order * known).sum() / known.sum().clamp(min=1)
            return loss

        def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
            data = features(kind, moments)
            self.seen[kind] = data
            if not self.trained:
                return self._untrained(kind, data["base"])
            inputs = [torch.from_numpy(data[k]).to(self.device)
                      for k in ("tokens", "static", "base")]
            with torch.no_grad():
                ahead, quantiles = self.network(
                    kind, *(x.expand(MEMBERS, *x.shape) for x in inputs))
                values = (2 * torch.sinh(quantiles)).mean(0) + inputs[2][:, None, None]
                values = values.cpu().numpy()
            if kind == "car":
                split = len(PACE_HORIZONS)
                return {PACE: values[:, :split].astype(float),
                        PACE_ANY: values[:, split:].astype(float)}
            return {AHEAD: torch.sigmoid(ahead).mean(0).cpu().numpy().astype(float),
                    GAP: values.astype(float)}

        @staticmethod
        def _untrained(kind: str, base: np.ndarray) -> Forecast:
            spread = np.interp(LEVELS, [0.05, 0.5, 0.95], [-2.0, 0.0, 2.0])
            if kind == "car":
                flat = np.tile((base[:, None] + spread)[:, None], (1, len(PACE_HORIZONS), 1))
                return {PACE: flat, PACE_ANY: flat.copy()}
            flat = np.tile((base[:, None] + 4 * spread)[:, None], (1, len(PAIR_HORIZONS), 1))
            return {AHEAD: np.full((len(base), len(PAIR_HORIZONS)), 0.7), GAP: flat}


def _recency(count: int, half_life: float) -> np.ndarray:
    weights = 0.5 ** (np.arange(count)[::-1] / half_life)
    return weights / weights.sum()
