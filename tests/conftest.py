import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from voiceaudit.generator import flatten_utterances, generate_dataset
from voiceaudit.perception import Perceiver


@pytest.fixture(scope="session")
def model():
    tr = generate_dataset(1500, "train", 11)
    X, y = flatten_utterances(tr)
    return Perceiver("ensemble").fit(X, y)
