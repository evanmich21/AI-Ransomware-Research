"""
dqn.py

(Optional) A stub for a Deep Q-Network (DQN) if you later want to replace the tabular
Q-learning agent with a neural net. This uses PyTorch.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F

class DQN(nn.Module):
    def __init__(self, state_dim, action_dim):
        super(DQN, self).__init__()
        # A simple 2-layer fully connected network
        self.fc1 = nn.Linear(state_dim, 64)
        self.fc2 = nn.Linear(64, action_dim)

    def forward(self, x):
        x = F.relu(self.fc1(x))
        return self.fc2(x)

if __name__ == "__main__":
    # Quick shape test: if state_dim=10, action_dim=4
    model = DQN(state_dim=10, action_dim=4)
    sample_input = torch.randn(1, 10)  # batch size 1
    output = model(sample_input)
    print("DQN output shape:", output.shape)  # should be [1, 4]
