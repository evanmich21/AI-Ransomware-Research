# agent/q_learning.py
import json, math, random
from typing import Iterable, Optional

class QLearningAgent:
    def __init__(
        self,
        num_states: int,
        num_actions: int,
        epsilon: float = 0.9,
        alpha: float = 0.5,
        gamma: float = 0.9,
        min_epsilon: float = 0.05,
        decay: float = 0.995,
        optimistic_init: float = 0.2,
        replay_capacity: int = 200,
    ):
        self.nS = num_states
        self.nA = num_actions
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.min_epsilon = min_epsilon
        self.decay = decay
        self.Q = [[optimistic_init for _ in range(self.nA)] for _ in range(self.nS)]
        self.good = []
        self.replay_capacity = replay_capacity
        self._step_count = 0

    def _ensure_table(self):
        # if a legacy dict or malformed table sneaks in, fix/reset
        if isinstance(self.Q, dict):
            try:
                self.Q = [list(self.Q[str(i)]) for i in range(self.nS)]
            except Exception:
                self.Q = [[0.2 for _ in range(self.nA)] for _ in range(self.nS)]
        # pad/crop rows if needed
        if len(self.Q) != self.nS:
            self.Q = (self.Q + [[[0.2]*self.nA]]*self.nS)[:self.nS]
        for i in range(self.nS):
            if not isinstance(self.Q[i], list) or len(self.Q[i]) != self.nA:
                self.Q[i] = [0.2 for _ in range(self.nA)]

    def choose_action(self, state: int, illegal_actions: Optional[Iterable[int]] = None) -> int:
        self._ensure_table()
        legal = set(range(self.nA))
        if illegal_actions:
            legal -= set(illegal_actions)
        if not legal:
            return random.randrange(self.nA)
        if random.random() < self.epsilon:
            return random.choice(list(legal))
        row = self.Q[state]
        best_a, best_q = None, -math.inf
        for a in legal:
            if row[a] > best_q:
                best_q, best_a = row[a], a
        return best_a if best_a is not None else random.choice(list(legal))

    def update(self, s: int, a: int, r: float, ns: int):
        self._ensure_table()
        best_next = max(self.Q[ns])
        td_target = r + self.gamma * best_next
        td_error = td_target - self.Q[s][a]
        self.Q[s][a] += self.alpha * td_error
        if r > 0:
            self.good.append((s,a,r,ns))
            if len(self.good) > self.replay_capacity:
                self.good.pop(0)
        self._step_count += 1
        self.epsilon = max(self.min_epsilon, self.epsilon * self.decay)

    def replay(self, k: int = 3):
        if not self.good: return
        for (s,a,r,ns) in random.sample(self.good, k=min(k, len(self.good))):
            best_next = max(self.Q[ns])
            td_target = r + self.gamma * best_next
            td_error = td_target - self.Q[s][a]
            self.Q[s][a] += self.alpha * td_error

    def save_q_table(self, path: str):
        with open(path, "w") as f:
            json.dump(self.Q, f)

    def load_q_table(self, path: str):
        with open(path, "r") as f:
            self.Q = json.load(f)
        self._ensure_table()
