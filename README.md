# AI Ransomware Master's Project

A reinforcement-learning cyber range built in Docker. An RL agent (Q-learning
and DQN) learns optimal ransomware attack sequences — encrypt, disable
backup, move laterally, exfiltrate — against a rule-based defense stack
(auto-restoring backups, EDR, file monitoring) inside an isolated
three-container sandbox. Every episode is logged and scored, and results are
compared across five defense configurations to measure which controls
actually stop an adaptive attacker.

## What's here

- `agent/` — the Q-learning and DQN reinforcement-learning agents
- `orchestrator/` — runs episodes and scenario sweeps against the sandbox
- `sandbox/defense/` — the blue-team side: backup watcher, EDR watcher, file
  monitor
- `analysis.ipynb`, `figs/`, `metrics_*.csv`, `logs/` — results, charts, and
  raw episode data across defense configurations
- `q_table.json`, `episode_log.json` — a trained agent's learned policy and
  its run log

## What's withheld

The `sandbox/actions/` scripts (the attacker's move set — encrypt, disable
backup, exfiltrate, lateral move) are intentionally left out of this public
repo. The Docker sandbox won't build as-is without them. That code is
available on request for academic or professional review.

## Findings

Early in training the agent encrypted first and the backup watcher rolled it
back — defense won. After training, it converged on the sequence disable
backup → encrypt → exfiltrate, bypassing the rollback entirely and succeeding
in roughly 80% of episodes by episode 20. The takeaway: a simple, well-tuned
defense beats a naive attack, but order and timing matter more than any
single control, and reinforcement learning finds the gap fast. Full writeup
and charts in `analysis.ipynb`.

## Context

Built as a graduate cybersecurity project to study how automated agents
probe and defeat common ransomware defenses, and which combinations of
controls (EDR, immutable backups, allowlisting) meaningfully reduce risk.
Everything ran locally in isolated Docker containers against synthetic data
— no real systems, networks, or files were ever involved.
