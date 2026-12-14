---
name: ml-training-perf-iteration
description: Iterative profiling-and-optimisation loop for PyTorch training/evaluation code that must stay result-equivalent - build a small repeatable harness in a resource-capped Docker container, time every stage (then go inside the dominant one), form and cheaply falsify optimisation hypotheses, implement the survivors via OpenSpec+TDD with the verbatim old code as an oracle, re-measure before/after, and finish with a short real-training sanity run on a few examples and few epochs. Use when a change touches ML model training/eval/post-processing code (loss, batch step, eval scoring, data loading) for speed or memory, when asked to profile or speed up training, or when openspec-full-cycle flags that a change touches PyTorch training.
---

# ML Training Performance Iteration

A disciplined loop for making a PyTorch training or evaluation step faster **without changing its results**: measure stage by stage, form hypotheses, kill the wrong ones cheaply, implement only what survives, prove equivalence against the old code, then check on a tiny real training run. Optimising from intuition wastes days; in one real case two natural-sounding fixes (larger prompt batch, `torch.compile` of the decoder) gave 0% and the real bottleneck (a per-item Python loop with GPU↔CPU syncs, 76% of eval time) was invisible until stages were timed individually.

## When to use

- A change touches how a PyTorch model is trained, evaluated or post-processed (training loop, loss, batch/step functions, eval/scoring, data loading) **and** is motivated by speed or memory, or could plausibly change speed or memory materially.
- The user asks to profile, find bottlenecks, parallelise or vectorise ML training/eval code.
- Invoked conditionally from `openspec-full-cycle` when the change touches ML training (see that skill).

Skip for pure refactors that provably do not touch hot paths.

## Rules that outrank everything below

1. **Never disturb a run that is already training.** Check `nvidia-smi` free VRAM, host RAM, and the trainer's PID before any experiment. Cap the experiment: container memory/CPU limits and an in-process VRAM cap (`torch.cuda.set_per_process_memory_fraction`). If the free VRAM is too small for a safe cap, ask the user before touching the GPU. State the risk you could not remove (e.g. "0.8 GB headroom left for the main run").
2. **Optimisations must be exact or provably within tolerance.** Never trade results for speed silently. If a change alters methodology (subsampling points, evaluating less often), it is not an optimisation: present it as a decision, not a fix.
3. **Never edit production code to add timers.** Put timed *copies* or monkeypatch wrappers next to the harness (experiment code derives, it does not extend production in place).
4. Report numbers you measured, with the scale they were measured at, and say what was inferred rather than measured.

## The loop

### 1. Build a small, representative, repeatable harness

- A handful of training crops/examples from 2–3 source documents plus a few validation ones, `batch_size=1` (or the smallest real value), **1 epoch**, fixed seed, full path including eval and visualisation. Run it in a resource-capped Docker container with the data mounted read-only and an output dir mounted read-write (see "Container recipe").
- Record wall time, peak host RSS, mean/median CPU cores (sample `/proc/self` every 0.5 s; **drop the first sample** — it divides cumulative CPU by a near-zero interval), peak CUDA allocation.

### 2. Stage timers first, `torch.profiler` second

- Wrap each stage (data decode, preprocessing, encoder forward, decoder forward, loss, backward, device→host copies, upsampling, post-processing/NMS, scoring, visualisation) with `perf_counter` timers, `torch.cuda.synchronize()` before and after GPU stages, keyed `train:` vs `eval:` by `torch.is_grad_enabled()`. Time nested functions inclusively and say which numbers overlap.
- Use `torch.profiler` **only in short windows** (first 1–2 calls of a hot function, a separate window for eval). A profiler over a whole run keeps every op event in RAM and gets OOM-killed (three runs died this way). Ignore the first window (cuDNN/autotune warm-up).
- Then go **inside** the dominant stage: copy the function into the harness with a `stage(name, sync=...)` context manager around every sub-step. The decisive finding is almost always one level below the first profile.
- Interpret honestly: forced syncs inflate synchronised stages by tens of µs per call; the real run overlaps some of that; absolute numbers at small scale do not transfer 1:1, proportions mostly do.

### 3. Hypotheses with a predicted gain, falsified cheaply

For each candidate write down: mechanism, predicted effect, the cheapest experiment that could disprove it. Typical ones and how they were disproved/confirmed:

| Hypothesis | Cheap test | What it taught |
|---|---|---|
| Decoder is launch-bound → raise prompt batch | rerun the real eval path at 2–4 sizes | No gain at 2×, OOM at 4×: cost scales per item, not per call |
| Kernel overhead → `torch.compile` the decoder | `--compile` flag on the same benchmark | +3% (noise) and slower once a new shape recompiles |
| Preprocessing repeated per chunk | per-call timer around the processor | 3–4 ms, ~4%: not worth it |
| Per-item Python loop with syncs dominates | inner stage timers | Confirmed: 76% eval, 53% train |

A benchmark that compares configurations must warm up once, keep weights fixed, and time each configuration after the warm-up for that shape. Check that results also agree across configurations (loss deltas, identical summaries), not just time.

### 4. Implement what survived — through OpenSpec, TDD, with an oracle

- Requirement text must state the equivalence contract (same loss to float tolerance; discrete outputs and scores exactly equal; same gradients; skipped items skipped identically, order preserved).
- **Oracle test:** keep the *verbatim old implementation* inside the test file as the reference and compare the new implementation to it on varied inputs (multiple crops, an item that gets skipped, non-integer size ratios, every loss variant). Compare gradients too.
- Because the old code *is* the oracle, the equivalence tests pass vacuously before you change anything. Prove they can fail: break the reference or an assertion, watch RED, restore.
- Verify any re-implemented library behaviour against the library itself (e.g. nearest-neighbour index maths vs PIL `NEAREST`, for up- and down-scaling and non-integer ratios), not against your own expectation.
- Keep numerics bit-identical where cheap (e.g. move integer counts to host and divide in float64) so downstream thresholds cannot flip.
- Do not let batched results pin big buffers (copy surviving per-item arrays out of a batch array).
- Give training a lean path (e.g. `return_masks=False`) when it consumes only part of the outputs; defaults keep behaviour.
- Never change a running process's code path: edits take effect on the next restart; say so.

### 5. Re-measure the same harness, same container

- Rerun the stage timers and the end-to-end benchmark; report before/after per stage and total, and the equivalence evidence on the **real model** (loss delta, identical masks/scores) not only the fake-model unit tests.
- If the gain is smaller than predicted, find out why before declaring done (the next-largest stage is now the target; iterate from step 2).

### 6. Short real-training sanity check

On the same few examples, same seed, 1–3 epochs: train with the old and the new code and compare the loss curves and the final eval metrics. They must match within numerical noise (state the tolerance). Compare wall time per epoch. This catches what unit tests cannot (autograd graph differences, memory growth, nondeterminism). Only then hand back to the user for acceptance.

## Container recipe (Docker, GPU, bounded)

- `docker run --gpus all --user $(id -u):$(id -g) --memory=<N>g --memory-swap=<N>g --cpus=<k> --shm-size=1g -e HOME=/tmp -e USER=<name> -e LOGNAME=<name>`; mount the project venv and its Python interpreter directory read-only **at the same absolute paths**, the HF cache read-only (`HF_HOME`, `HF_HUB_OFFLINE=1`), data read-only, an output dir read-write. No image build needed (disks are often full).
- A CUDA *runtime* image has no C compiler: for `torch.compile`/Triton use an image that has `cc`. Inductor needs a resolvable user name (`USER`/`LOGNAME`) when the host uid is not in the container's passwd.
- Drop `--rm` while debugging so `docker inspect` shows `OOMKilled` and the exit code (137 + `OOMKilled=true` = memory limit).
- Run detached with `setsid nohup ... < /dev/null`, log to a file, and wait with a Monitor on the log (`until grep -q ...`), never `sleep` loops.

## Reporting format

1. What was measured (scale, harness, container limits) and what is inferred.
2. Per-stage table (time, share, per-call) for train and eval separately.
3. Each hypothesis → result (confirmed / refuted, with the numbers).
4. Before/after, with equivalence evidence.
5. Residual risks (VRAM headroom, scale differences, things not tested).
6. Next largest bottleneck.

