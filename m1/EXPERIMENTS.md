# M1 experiments

These notes document earlier experiments. See the [4.2 beta source](https://github.com/semsturgut/qwen4m1/tree/v4.2.0-beta.2) for its diagnostic flags. The current stable release uses V2.

## 4.0 · Direct activation reads

The optional Q4_DIRECT=1 path reads each activation through the original route indices. Eight routed experts and one shared slice give a stride of nine. It keeps the existing grouping and slot protection. Both resident experts and newly loaded experts use the same rule. The fast path requires eight-row MMA tiles, at most 16 input rows and compatible formats.

| Path | First run | Reverse order | Pooled tokens/s | Median TTFT |
| --- | ---: | ---: | ---: | ---: |
| [Control](results/v40-control.csv) | 24.50 | 24.73 | 24.62 | 525 ms |
| [Direct](results/v40-direct.csv) | 24.74 | 24.12 | 24.43 | 526 ms |

The gain did not repeat. Direct reads remain opt-in. [Tile counts](results/v40-tiles.csv) include warmup and exclude the shared expert. Bucket 9 holds nine or more rows. About 77–79% of tiles used one or two rows. GPU span, host work and host resume times overlap.

The synthetic IQ2_XXS, IQ2_S, Q8_0 and Q4_0 fixture checked streamed against resident output bit for bit. Full responses can still vary. In one historical run, the model passed 11 of 12 short questions and both tool-call tests. It missed SQL COUNT(DISTINCT) and a Python sum. The Swift answer included unwanted prose.

## 4.1 · Reuse IQ2_XXS weights

The candidate decodes a group of IQ2_XXS weights once when two active rows use it. Each row keeps its own accumulation order. Other formats and row counts retain the existing column path.

[Layer timings](results/v41-metal.csv) use the resident 35B fixture on M1, seven samples per measurement, in reference, candidate, candidate, reference order. Negative change means less GPU time. Four input rows drawn from a shared expert pool took 12.88% less time. One random row took 1.27% more. The fixture measures a layer with synthetic routing and excludes SSD streaming.

```sh
make -j4 build/engine-tests/gguf-moe-benchmark
build/engine-tests/gguf-moe-benchmark build/splash.metallib 35b 7 iq2xxs iq2s q80
```

## Local trials

Historical V2, TPS85 and 4.0 runs used six English and Turkish prompts. The public suite uses six English prompts. Do not combine the two suites. The 192-token trial below needs ports 8099 and 18190 free and a new output directory for every run. It uses a temporary cache and leaves the model switcher alone.

```sh
make -j4
sh m1/tests/verify-m1.sh
python3 m1/tests/trial.py build/direct-a --direct 1 --profile
python3 m1/tests/trial.py build/control-a --direct 0 --profile
python3 m1/tests/trial.py build/control-b --direct 0
python3 m1/tests/trial.py build/direct-b --direct 1 --qa
python3 m1/tests/report.py build/direct-a build/direct-b
python3 m1/tests/report.py build/control-a build/control-b
```

The first pass profiles both modes. The second disables profiling. Quality checks follow the speed trials. Results depend on device load, caching, memory pressure, outputs and prompt mix.

## 4.2 · Synchronization and read-ahead pressure

One stress run uncovered a staging failure while an unrelated SSD prefetch was still writing into a place needed by a mandatory read. The compact staging pool can use all its places in one round. The fix waits for those outstanding writes only when the required reads would otherwise run out of space. Required experts remain protected. Three consecutive runs of the mixed-format fixture passed after the fix. This is a correctness change. It does not establish a speedup.

```sh
Q4_SYNC_PROFILE=1 sh m1/tests/verify-m1.sh
Q4_SYNC_PROFILE=1 python3 m1/tests/trial.py build/sync --direct 0
python3 m1/tests/sync.py build/sync/engine.log
```

Each sample covers a host step with a concurrent GPU command. The report prints mean microseconds per sample. The first interval measures GPU restart relative to CPU completion. The second starts after both the concurrent GPU work and CPU work have finished. The last measures host work extending beyond GPU completion. These are timing estimates and can include scheduling and wake-up latency. They are not additive. Leave the environment variable unset for throughput tests.

### M1 synchronization trace

A separate source build ran the English suite with `Q4_SYNC_PROFILE=1` on a 16 GiB M1. Across 8,080 concurrent host steps, including warmup and prefill, the mean interval from CPU completion to GPU restart was 855.3 µs. Only 60.7 µs on average followed completion of both dependencies. Host work extended 220.3 µs past GPU completion on average.

Treating the entire 855.3 µs as removable would overstate the opportunity. Start by measuring host work on the critical path and the number of accepted tokens per cycle. The instrumented pass reached 27.13 pooled tokens/s. The difference from the packaged run shows why a single comparison cannot establish a small speedup. We exclude this diagnostic pass from the release table.
