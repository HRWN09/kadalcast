# Chapter 5: The deep-learning model

## 5.1 Convolutions in one paragraph
A **convolution** slides a small learned filter (3 × 3 here) over a map and outputs a new map that responds to
local patterns: edges of a warm patch, a gradient along the coast. Stacking layers lets later filters see larger areas.
The *same* filter is used everywhere (**weight sharing**), so a pattern learned off Oman also helps off Karwar. This is
why convolutional networks suit gridded climate data.

## 5.2 The U-Net
A **U-Net** (Ronneberger et al., 2015) has two halves:

```
input 24×112×112
  enc1 (32 ch, 112²) ───────────────────────────────┐ skip
     ↓ max-pool                                       │
  enc2 (64 ch, 56²) ─────────────────────┐ skip       │
     ↓                                    │            │
  enc3 (128 ch, 28²) ──────┐ skip         │            │
     ↓                      │             │            │
  bottleneck (256 ch, 14²)  │             │            │
     ↑ up-conv              │             │            │
  dec3 (128 ch, 28²) ◄──────┘             │            │
     ↑                                    │            │
  dec2 (64 ch, 56²) ◄─────────────────────┘            │
     ↑                                                 │
  dec1 (32 ch, 112²) ◄─────────────────────────────────┘
  heads: μ (28 maps), σ (28 maps)
```

The **encoder** shrinks the map to see basin-scale patterns (ENSO-driven warming, monsoon currents). The **decoder**
grows it back. The **skip connections** copy fine detail from the encoder straight to the decoder, so 25 km coastal
structure survives. Each block is two 3 × 3 convolutions with **GroupNorm** (normalisation that works with small batches)
and **GELU** activations, plus a residual shortcut. There is dropout in the deeper blocks. The total is 2.0 M parameters
(`src/kadalcast/models/unet.py`).

## 5.3 Two design ideas that make it work
**(1) Residual on damped persistence.** The mean forecast is

`μ_L = sigmoid(a_L) · SSTA_today + U-Net correction_L`

Each lead *L* has its own learnable damping *a_L*, and the correction head starts at zero. Before any training the
model already *is* a sensible damped-persistence forecast. Training only has to learn the departures, so it is faster
and more stable.

**(2) A probability distribution, not a single number.** A second head outputs **σ** (via `softplus`, so it is always
positive). The forecast for each cell and lead is a Gaussian N(μ, σ²). The heatwave probability is then

`P(heatwave) = P(SSTA > thr) = 1 − Φ((thr − μ) / σ)` where Φ is the standard normal CDF.

The same formula with `thr + 0.5` and `thr + 1.0` gives the Alert and Warning probabilities. One model gives
anomalies, uncertainty and event probabilities.

## 5.4 The loss function
`hybrid_loss()` adds two terms, computed only over ocean cells:

* **Gaussian negative log-likelihood (NLL):** `log σ + ½((y − μ)/σ)²`. It rewards being accurate *and* honest about
  uncertainty. A model that is too confident (small σ) and wrong is punished heavily.
* **Binary cross-entropy (BCE)** on the derived probability against the observed heatwave yes/no. This directly trains
  what users care about, the event probability. Because Φ is differentiable, gradients flow through the formula back into μ and σ.

## 5.5 Training (`src/kadalcast/train.py`)
* **AdamW** optimiser (Adam with decoupled weight decay 1e-4), batch size 16, gradient clipping at 1.0.
* **One-cycle learning-rate schedule:** warm up to 1.5e-3, then cosine-decay to near zero.
* Each epoch draws **3,500 random training issue dates** (neighbouring days are nearly identical, so sampling a subset
  per epoch loses little and keeps an epoch to ~4 minutes on 4 CPU cores).
* After every epoch, the **validation loss** (2015–2018) is computed and the best checkpoint is kept.
* The full optimiser, scheduler and random-number state is saved every epoch, so training can **resume** after an interruption
  (`--resume`). This mattered: the cloud machine limited background jobs to 2 hours.

## 5.6 What actually happened (an honest story)
* **Member 1** reached its best validation loss (0.254) at **epoch 4**, after which training loss kept falling but
  validation loss rose. This is classic **overfitting**, here to the cooler 1982–2014 climate.
* Diagnosis: the validation years are warmer than the training years, and the model was learning the training era's habits.
* Remedy tried: **climate-shift augmentation**. For 80% of training samples, add a random basin-wide offset
  δ ~ U(−0.4, +1.0) °C to every anomaly input *and* to the targets, while keeping thresholds fixed. This teaches
  "a persistently warmer background means a higher heatwave chance". **Member 2** used it and peaked at **epoch 11**
  (0.263).
* Selection on validation (lead-averaged): the **average of both members** beat each alone on RMSE, Brier skill, CRPS
  and AUC. Augmentation alone did *not* beat the plain model, but the two make a useful, diverse **ensemble**. The ensemble
  was chosen *before* looking at the test set, and the test set confirmed it.

![Training curves](../figures/training_curves.png)

## 5.7 Ensembles
Two independently trained networks make different mistakes. Averaging their **probabilities** (and combining their
Gaussians as a mixture: mean of μ, total variance = mean(σ² + μ²) − μ̄²) improves both accuracy and calibration.
`Forecaster.mixture()` and `Forecaster.mixture_exceed()` in `inference.py` do exactly this.

## 5.8 Checkpoint
* Draw the U-Net and explain what the skip connections are for.
* Derive P(heatwave) from μ and σ.
* Why add BCE to the NLL? Why not use BCE alone?
* Tell the overfitting story in 60 seconds, including what you tried and what worked.
