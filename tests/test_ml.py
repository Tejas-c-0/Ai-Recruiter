from ml.bias import compare
from ml.train import sample, train


def test_training(tmp_path):
    p = tmp_path / "sample.csv"
    sample(p)
    assert train(p)["auc"] > 0.7
    assert compare([dict(group="a", score=80)] * 10)["a"]["median"] == 80
