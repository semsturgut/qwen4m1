# Roadmap

Our priority order is sustained token throughput, time to first visible token, memory use, then task quality. Each experiment keeps target verification enabled. We aim to retain the Q2 profile and 131,072-token capacity.

| Stage | Experiment | Decision |
| --- | --- | --- |
| 4.0 | Read activations in place for streamed Metal experts | Off by default. The first gain did not repeat. |
| 4.1 | Share IQ2_XXS weight decoding between two active rows | [GPU measurements](m1/results/v41-metal.csv) show the largest benefit on shared routes. Test whole requests separately. |
| 4.2 | Added synchronization timing and a staging fix for SSD reads under pressure | [Measured 60.7 µs](m1/EXPERIMENTS.md#m1-synchronization-trace) after both dependencies finished on average. Next, test draft width. |
| 4.3 | Choose draft width using time per accepted token | Compare against the 0.85 threshold on held-out coding tasks and tool calls. |
| 4.4 | Overlap expert reads and compute, evaluate the memory budget | Measure read traffic, swap growth and retrieval at 8K, 32K, 64K and near 128K. |

## What would 30 tokens per second require?

The historical TPS85 run averaged 2.77 tokens per cycle and 112 ms per cycle. Keeping that yield and reaching 100 ms would give about 27.7 tokens/s. At 92 ms the estimate is 30.1 tokens/s. A more ambitious 35 tokens/s would need 3.5 tokens every 100 ms. Longer drafts can also cost more to verify. These are arithmetic scenarios, not benchmark results.

## How we decide

Run fresh-cache comparisons in both orders. Report pooled decode speed, median request speed, median first-token latency, memory pressure and task failures. A gain on a synthetic kernel needs an end-to-end check before we count it as a user-facing improvement. Test the same GGUF, prompt set, output budget and sampling settings when comparing engines. Publish the flags whenever the backends require different configurations.

The small-batch approach draws on [MLX-LM](https://github.com/ml-explore/mlx-lm/blob/ba37bdb78c9990b248a22a3b9994eb30722ace08/mlx_lm/layers/moe.py#L203). Related work includes [DFlash-MLX](https://github.com/bstnxbt/dflash-mlx) and [StreamLX](https://github.com/srcterm/streamlx).
