"""Model export (PyTorch -> ONNX) and torch-free inference with onnxruntime."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from kadalcast.config import ARTIFACTS_DIR

ONNX_PATH = ARTIFACTS_DIR / "kadalcast_unet.onnx"


def deployed_members() -> list[Path]:
    """ONNX ensemble members used in production (kadalcast_unet_m*.onnx), else the single model."""
    members = sorted(ARTIFACTS_DIR.glob("kadalcast_unet_m*.onnx"))
    return members or [ONNX_PATH]


def export_onnx(ckpt_path: Path = ARTIFACTS_DIR / "unet.pt", out_path: Path = ONNX_PATH) -> Path:
    out_path = Path(out_path)
    import torch

    from kadalcast.models.unet import ProbUNet

    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    model = ProbUNet(ck["in_ch"], ck["n_leads"], base=ck["base"])
    model.load_state_dict(ck["state_dict"])
    model.eval()
    x = torch.randn(2, ck["in_ch"], 112, 112)
    torch.onnx.export(model, (x,), str(out_path), input_names=["x"], output_names=["mu", "sigma"],
                      dynamic_axes={"x": {0: "batch"}, "mu": {0: "batch"}, "sigma": {0: "batch"}}, opset_version=17,
                      dynamo=False)
    # Verify numerical parity
    with torch.no_grad():
        mu_t, sg_t = model(x)
    f = Forecaster([out_path])
    mu_o, sg_o = f.predict(x.numpy())
    err = max(float(np.abs(mu_o - mu_t.numpy()).max()), float(np.abs(sg_o - sg_t.numpy()).max()))
    print(f"exported {out_path} ({out_path.stat().st_size/1e6:.1f} MB), max |torch - onnx| = {err:.2e}")
    assert err < 1e-3, err
    return out_path


class Forecaster:
    """onnxruntime wrapper for one model or an ensemble of Gaussian members.

    * ``predict_members`` -> (mu, sigma) of shape (M, B, L, H, W)
    * ``predict``         -> mixture mean and total spread, shape (B, L, H, W)
    * ``exceed_prob``     -> mixture probability of exceeding ``thr`` (mean of member probabilities)
    """

    def __init__(self, paths: Path | list[Path] | None = None, threads: int | None = None):
        import os

        import onnxruntime as ort

        threads = threads or int(os.environ.get("KADALCAST_THREADS", "4"))

        if paths is None:
            paths = deployed_members()
        self.paths = [Path(p) for p in (paths if isinstance(paths, (list, tuple)) else [paths])]
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        self.sessions = [ort.InferenceSession(str(p), sess_options=so, providers=["CPUExecutionProvider"])
                         for p in self.paths]

    def predict_members(self, x: np.ndarray, batch_size: int = 16) -> tuple[np.ndarray, np.ndarray]:
        out_mu, out_sg = [], []
        for sess in self.sessions:
            mus, sgs = [], []
            for k in range(0, len(x), batch_size):
                mu, sg = sess.run(None, {"x": x[k : k + batch_size].astype(np.float32)})
                mus.append(mu)
                sgs.append(sg)
            out_mu.append(np.concatenate(mus))
            out_sg.append(np.concatenate(sgs))
        return np.stack(out_mu), np.stack(out_sg)

    @staticmethod
    def mixture(mus: np.ndarray, sgs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mu = mus.mean(0)
        sigma = np.sqrt(np.maximum((sgs**2 + mus**2).mean(0) - mu**2, 1e-6))
        return mu.astype(np.float32), sigma.astype(np.float32)

    def predict(self, x: np.ndarray, batch_size: int = 16) -> tuple[np.ndarray, np.ndarray]:
        return self.mixture(*self.predict_members(x, batch_size))

    @staticmethod
    def mixture_exceed(mus: np.ndarray, sgs: np.ndarray, thr: np.ndarray) -> np.ndarray:
        from kadalcast.metrics import exceed_prob_np

        return np.mean([exceed_prob_np(m, s, thr) for m, s in zip(mus, sgs)], axis=0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Export PyTorch checkpoints to ONNX (with a parity check).")
    ap.add_argument("--ckpt", nargs="+", default=[str(ARTIFACTS_DIR / "unet.pt")])
    ap.add_argument("--out", nargs="+", default=None, help="output paths (default: kadalcast_unet_m<i>.onnx)")
    a = ap.parse_args()
    outs = a.out or [str(ARTIFACTS_DIR / f"kadalcast_unet_m{i}.onnx") for i in range(len(a.ckpt))]
    for c, o in zip(a.ckpt, outs):
        export_onnx(Path(c), Path(o))
