# V2 release policy

V2 is the current release and default engine. Further optimization work is paused. The following experiments are retained for reference.

## Archived roadmap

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

## Performance scenarios for the next experiments

These estimates change one variable at a time. They are conditional calculations and may overlap.

| Experiment | Where it matters | What would move the result |
| --- | --- | --- |
| Adaptive draft length | Repetitive code and predictable edits | Moving from 2.77 to 3.00 verified tokens at 112 ms per cycle gives 26.8 vs 24.7 TPS (+8.3%). The gain disappears at about 121 ms. |
| Overlap expert reads with Metal | Routes missing the in-memory expert cache | Hiding 3–6 ms of a 112 ms cycle improves TPS by 2.8–5.7% at fixed yield. Cache hits leave less work to hide. |
| Prefix reuse | Follow-up turns with the same tools and history | Reusing 75% of a prefix that takes 400 ms to process could save about 300 ms of TTFT before restore costs, assuming linear prefill. New prompts gain nothing. |
| Expert cache sizing | Long conversations under memory pressure | Giving 512 MiB back to the system frees 3.1% of a 16 GiB Mac's capacity if those pages stay free. More SSD reads can lower TPS. Measure at 8K through 128K before changing defaults. |

## Standalone Metal comparison

We built [filliptm's Metal engine](https://github.com/filliptm/qwen4-35b-a3b-metal-inference/tree/76923b3) on M1. Its tree verification fixture passed. The oQ2.5e MLX checkpoint failed to load because the engine inferred a 4,096-wide embedding where the config specifies 2,048. Benchmark the recommended MLX 4-bit checkpoint separately and include memory pressure, initial prompt time and output quality before deciding whether to switch.

If the existing engine remains faster or fits better, evaluate these experiments individually.

1. Compare confidence calibration and an early exit on unlikely drafts against the existing per-step cost model. Report time per accepted token on coding, prose and tool calls.
2. Try a second branch only on ambiguous first tokens. Include extra expert reads and check recurrent state and KV rollback after rejection.
3. Profile routing and gate/up fusion on resident expert hits. Keep the SSD path separate until we know how often routing must complete before a read can start.

## What to retain after the V2 comparison

Keep V2 as the speed reference for Swift. The 4.2 tag preserves the staging fix and synchronization measurements for future reference. The [512-token runs](m1/results/long) favor V2 for latency and throughput, and 4.2 for memory and expert read volume. To isolate the cause, vary the verification threshold, elastic expert allocation and two-row Metal path independently on the same build. Check correctness and memory pressure alongside throughput. Before choosing a default for agent work, repeat with long input histories, tool calls and cache reuse at 8K, 32K and near 128K.
