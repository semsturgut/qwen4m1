# Comparing engines on the same Mac

The test driver sends a warmup followed by six separate English requests. Each is limited to 96 output tokens at temperature zero with thinking off. It records prompt lengths, reported cache use, first visible text latency and token rate. It discards all model text.

Use one running server at a time and a fresh cache for each server. The reference target is the Unsloth UD-IQ2_XXS GGUF paired with the ISTA BF16 n-gram table. Install qwen4m1, run `qwen4m1 pull`, and use a checkout for the Python test driver. The comparison also needs the official [Splash-M1 1.8.0-m1](https://github.com/paperniuk/splash/releases/tag/1.8.0-m1) command and [Unsloth llama.cpp b13146-mix-b2e591c](https://github.com/unslothai/llama.cpp/releases/tag/b13146-mix-b2e591c) binaries. All three servers use loopback port 18190.

## 1. Start one engine

For qwen4m1, use the installed CLI.

```sh
Q4_CACHE_DIR="$(mktemp -d)" qwen4m1 serve
```

For Splash-M1, run this from the source checkout to reuse the same model and draft paths.

```sh
(
  set -eu
  model_dir=$(python3 -B -c 'from m1.ud import prepare; print(prepare())')
  draft=$(python3 -B -c 'from m1.ud import DRAFT; print(DRAFT)')
  splash-m1 serve --model unsloth/Qwen4-35B-A3B-GGUF:UD-IQ2_XXS \
    --model-dir "$model_dir" --draft-model "$draft" --offline --language-only \
    --host 127.0.0.1 --port 18190 --max-context 131072 --kv-format nvfp4 \
    --default-reasoning-effort off --persistent-cache --cache-dir "$(mktemp -d)" \
    --max-cache-disk 24GiB
)
```

For the tuned Splash run, append `--max-concurrent-requests 1 --ple-memory 96M` to the same command with a fresh cache.

For Unsloth, use the llama-server executable from the indicated release. Set LLAMA_SERVER to its path. The first 14 layers use CPU experts because full GPU placement previously exceeded the memory budget on this 16 GiB Mac.

```sh
(
  set -eu
  model_dir=$(python3 -B -c 'from m1.ud import prepare; print(prepare())')
  "${LLAMA_SERVER:?Set LLAMA_SERVER to the Unsloth executable}" \
    -m "$model_dir/Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf" \
    --host 127.0.0.1 --port 18190 -c 131072 -np 1 --lazy-mode on \
    -ctk q4_0 -ctv q4_0 -fa on --reasoning off --no-webui --no-warmup \
    --fit off -ngl 99 --cache-ram 0 -ub 64 -b 512 --no-repack \
    --no-cache-prompt --spec-type draft-mtp --spec-draft-n-max 2 -ncmoe 14
)
```

## 2. Run the matching command in another terminal

Use only the line for the engine currently running. Stop that engine before starting the next one.

```sh
python3 m1/tests/compare.py qwen4m1 > qwen4m1.csv
python3 m1/tests/compare.py stock > stock.csv
python3 m1/tests/compare.py tuned > tuned.csv
python3 m1/tests/compare.py unsloth --llama > unsloth.csv
```

## 3. Compare the four files

```sh
python3 m1/tests/summarize.py qwen4m1.csv stock.csv tuned.csv unsloth.csv
```

Each request contributes 95 timed tokens, measured between the first nonblank content and final content events. Pooled speed divides total timed tokens by total elapsed decode time, using the per-request rates rounded to two decimals. Median TTFT excludes startup. A blank cache field means the backend did not report a value. Different templates may change prompt counts. A single pass is descriptive. Repeat in reverse order to check thermal and background effects.

The historical V2 data used different prompt languages. The layer benchmark uses synthetic routing. Neither is a direct comparison to this English suite.

## Published 4.2.0-beta.2 run

The [six rows per engine](results/english) came from one pass in this order — installed beta, stock Splash-M1, then Unsloth llama.cpp. The beta also ran a CLI check and a quality check after its timed requests. Stock Splash-M1 logged insufficient free memory to prepare its three- and four-lane pipelines at startup. All measured requests ran sequentially. The servers used fresh application caches, while macOS could retain file pages across runs.

From the repository root, reproduce the table with Python 3.

```sh
python3 m1/tests/summarize.py m1/results/english/eng-qwen4m1.csv \
  m1/results/english/eng-stock.csv \
  m1/results/english/eng-unsloth.csv
```

The stock server had a higher median per-request rate than the beta. Its slower requests took enough time to lower its pooled rate. The pooled rate answers how long the whole set took to decode, excluding first-token latency.

All 18 requests reported zero cached input tokens. Prompt lengths matched across engines. A system-wide swap snapshot during the Unsloth run showed about 3 GiB in use. This is a system total across applications and does not measure the server's own memory footprint. Unsloth performed substantially better on the earlier mixed-language suite. Results on other Macs or under different memory pressure may vary.

Tuned Splash-M1 failed during warmup on three attempts. The macOS reserve was 1,638 MiB and the server reported 1,503, 1,583 and 1,517 MiB reclaimable. We kept the reserve intact and omitted that profile from this pass. Its historical results remain available in the README.

## Reverse-order retest

Run stock first and the installed beta second, using the commands above. The [retest files](results/retest) contain the second six requests for each engine. Pool the twelve rates per engine across both passes using the harmonic mean because output lengths match. Compute median TTFT across the twelve requests. The fastest complete request is the maximum of those rates. The earlier source-build diagnostic CSV is separate and excluded from these calculations.

For the retest only, sample `/status` about once a second while requests are active. Record `memory_governor.host_telemetry.phys_footprint_bytes` for the server process and read `memory_actual.peak_bytes` after the last request for the Metal peak. Divide by 2^30 for GiB. These measures overlap. Do not add them. The highest observed process sample can miss transient peaks. Memory pressure changes how much expert data stays resident.

## Swift and Unsloth on the same engine

[Trial data](results/swift) uses the same English driver with fresh caches. Run ab in order IQ2_S, IQ2_XXS, Unsloth and ba in reverse order. Both Swift variants used their own IQ4_NL table. The Unsloth target used the ISTA BF16 table. All three used the same DFlash2 draft, 0.85 verification threshold, single request, 10,400 MiB budget, 64 MiB PLE cache, automatic placement, BF16 state and NVFP4 KV. Thinking was off. The short quality check followed each ab trial.

For Swift use a source checkout and the two matching shards from [UkisAI](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-GGUF/tree/660ec6cb76afef682697c24d03c331ee2d9c0d05). Set SWIFT_DIR to a directory containing only the selected pair and DRAFT to the local RadixArk DFlash2 snapshot. For the larger variant change the model suffix to IQ2_S and switch directories.

```sh
./qwen4m1 serve --model ukisai/Swift-Qwen4-35B-A3B-GGUF:IQ2_XXS \
  --model-dir "$SWIFT_DIR" --draft-model "$DRAFT" --offline --language-only \
  --host 127.0.0.1 --port 18190 --max-context 131072 --kv-format nvfp4 \
  --default-reasoning-effort off --persistent-cache --cache-dir "$(mktemp -d)" \
  --max-cache-disk 24GiB
```

The earlier beta required manual Swift settings. Version 2.0.0 detects these Swift identifiers automatically. The model and table both change in this comparison. It cannot isolate the effect of training or quantization.

## Swift rollback check on M1

[Raw measurements](results/rollback) in execution order. Each build ran the same six short text prompts at 96 output tokens each, with fresh caches, a 131072-token window, 10400 MiB budget and thinking off. Vision runs loaded the Swift BF16 projector without sending images. Earlier builds used the same Swift files and draft with their own verification policies. All runs reported memory pressure warnings and nominal thermal state. A download was active.

| Build | Vision | Pooled TPS | Best request TPS | Median TTFT (ms) | End footprint (GiB) | Initial expert slots |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4.2 A | On | 23.72 | 30.34 | 832 | 8.55 | 4808 |
| V2 | On | 25.95 | 30.71 | 710 | 8.92 | 5180 |
| V3 | On | 25.92 | 33.09 | 684 | 8.56 | 4808 |
| 4.2 | Off | 27.26 | 33.77 | 539 | 8.44 | 5718 |
| 4.2 B | On | 24.05 | 31.70 | 767 | 8.55 | 4808 |

The two 4.2 vision runs pooled at 23.88 TPS. V3 is a useful control for isolating verification policy and Metal changes because it had the same slot count. Repeat with interleaved trials before changing the default. No older build ran text-only in this check.

## Five rounds with Swift images enabled

[Per-request rates, build IDs and telemetry](results/five) for 15 server launches on M1. Each launch used the Swift IQ2_XXS pair, Swift BF16 projector, DFlash2, a fresh cache, one lane, 10,400 MiB budget, 64 MiB PLE cache, NVFP4 KV, 128K capacity and thinking off. Run order was 2/3/4, 3/4/2, 4/2/3, 4/3/2, 3/2/4, where 4 denotes 4.2. Each server ran the English suite followed by a separate blue square recognition check. All 15 returned the correct color.

| Version | Round 1 | 2 | 3 | 4 | 5 | Mean TPS | Median text TTFT | Mean footprint |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V2 | 23.45 | 23.04 | 25.54 | 25.69 | 26.38 | 24.82 | 595 ms | 8.90 GiB |
| V3 | 24.83 | 24.79 | 23.85 | 24.67 | 24.54 | 24.54 | 699 ms | 8.55 GiB |
| 4.2 | 22.73 | 23.97 | 18.10 | 22.79 | 25.71 | 22.66 | 683 ms | 8.60 GiB |

Mean TPS averages five unrounded pooled rates. TTFT covers 30 short text requests per build. Process footprint was sampled after each text suite. A background download stopped during round four. All runs started under memory pressure. The third 4.2 run started at fair thermal state. Excluding the entire third round yields 24.64, 24.71 and 23.80 TPS respectively. V2 and V3 are close enough that their throughput ranking depends on the sample.

## Swift and Unsloth across two multimodal engines

[Five rounds per combination](results/cross) on the 16 GiB M1. Every launch used a fresh cache, one warmup, six 96-token text requests, then one blue square check. Vision stayed enabled with each model's own BF16 projector. All 20 images were recognized. The model and n-gram table change together. Both engines used DFlash2, one lane, 128K capacity, 10,400 MiB, 64 MiB PLE, automatic weights, NVFP4 KV, BF16 state and thinking off. Stock means the original Splash-M1 1.8.0-m1 binary with matched flags. All launches started at nominal thermal state.

| ID | Engine and model | Mean TPS | Best request | Median text TTFT | Median image TTFT | Mean process GiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | V2 Unsloth | 24.69 | 30.85 | 590 ms | 1.42 s | 8.88 |
| B | Stock Unsloth | 24.02 | 30.60 | 966 ms | 1.79 s | 8.86 |
| C | V2 Swift | 25.50 | 32.42 | 567 ms | 1.42 s | 8.90 |
| D | Stock Swift | 23.79 | 32.06 | 1037 ms | 1.91 s | 8.89 |

Order was ABDC, BCAD, CDBA, DACB, BDAC. Mean TPS averages the five unrounded pooled rates. Text TTFT covers all 30 requests per combination. Footprint was sampled after each text suite. V2 won all five Swift rounds and four Unsloth rounds. Short prompts and a single image fixture have limited predictive value for long agent sessions.

## Longer Swift outputs with vision enabled

The [six CSVs](results/long) cover separate launches in V2, V3, 4.2, 4.2, V3, V2 order. Each used the same model, projector and limits as the five-round comparison. We sent an eight-token warmup ("Say hello.") followed by two text prompts, temperature zero, thinking off, no cached prompt tokens. Each generated 512 tokens. These are longer outputs with short inputs. They do not measure long histories, tool use, sustained thermal load or correctness.

1. Write a complete Python LRU cache with type hints, docstrings, and 15 detailed unit tests. Start with the code.
2. Give 30 detailed examples of SQL join errors, each with a broken query and corrected query.

Run `python3 -B m1/tests/review.py` from the repository root to recompute the short and long tables. For the longer responses, pooled speed divides 2,044 timed tokens by the sum of their decode durations estimated from rounded per-request rates. Wall time includes first-token latency and stream completion across all four requests, excluding startup and warmup. Expert MB/token uses the change in `streamed_experts.decode.read_bytes` divided by all 2,048 output tokens and one million. The operating system may serve these reads from memory. This counter cannot measure physical disk traffic or SSD wear. Mean process footprint uses four samples taken immediately after generation.

## M1 expert read-ahead

The default ranks missing experts by their summed routing weights.
It skips resident experts before sorting, reuses the prediction buffer,
and avoids waking SSD workers for a halted queue or while another foreground
read is still active. Set `Q4_LOW_IO=1` in the server environment (alongside
`Q4_M1_V2=1`, which `./qwen4m1 serve --model ...` sets for the tested
single-request models) to prefetch at most one missing expert per next-layer
prediction during single-lane M1 decode. For a one-round single-lane decode
load with resident work, this mode also skips a separate GPU spin command;
multi-lane decode keeps full read-ahead and stays awake. Both modes read
every expert the router selects, including any missed predictions.

Use the same Swift IQ2_XXS weights, BF16 projector and DFlash2 draft on both
builds. Build each with `make -j4`. Run one server at a time with an empty
cache directory for each launch. Use the benchmark driver from the PR for
both servers.

```sh
cache=$(mktemp -d)
./qwen4m1 serve --model ukisai/Swift-Qwen4-35B-A3B-GGUF:IQ2_XXS \
  --model-dir "$SWIFT_DIR" --draft-model "$DRAFT" --mmproj "$MMPROJ" \
  --offline --host 127.0.0.1 --port 18742 --max-context 131072 --kv-format nvfp4 \
  --default-reasoning-effort off --persistent-cache --cache-dir "$cache" \
  --max-cache-disk 24GiB --ple-memory 64M --max-concurrent-requests 1 \
  --max-memory 10400M --weights auto --state-format bf16
```

From another shell, after the server is ready, run
`python3 m1/tests/bench.py run.jsonl --port 18742 --suite experts`.
Use a fresh output path for each launch. The driver sends an eight-token
warmup, six 96-token prompts, then two 512-token coding prompts. Exclude the
warmup. Confirm that every measured response reached its limit and had zero
cached prompt tokens.

For each run, divide the sum of `output - 1` by the sum of
`(output - 1) / tps` to pool the rounded streaming rates. Report the median
`ttft_s` and the mean post-request process footprint. Divide the sum of
`decode_mb` by total output tokens to measure expert data requested per
token. This counter includes speculative reads. The OS can serve some reads
from memory. It cannot tell us how many bytes reached the SSD or how much
energy the machine used. In `results/experts.csv`, the `missed` column is
`streamed_experts.decode.read` (total cache misses, including
`used_prefetch`); demand reads that missed read-ahead are
`missed - used_prefetch`.

### Swift IQ2_XXS on a 16 GiB M1

[Per-request results](results/experts.csv) cover two server launches per
configuration, eight timed requests per launch. Each configuration produced
3,200 tokens. Vision was enabled. The input prompts were short and the
server allowed 131,072 tokens. These runs do not measure long histories.

| Configuration | Short tok/s | Code tok/s | Pooled tok/s | Median TTFT (ms) | Expert MB/token | Mean GiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V2 (c21e1663) | 26.85 | 34.09 | 31.09 | 558 | 48.52 | 8.907 |
| PR default | 27.09 | 33.14 | 30.69 | 559 | 49.00 | 8.900 |
| Low I/O experiments | 26.30 | 33.41 | 30.46 | 559 | 29.13 | 8.903 |

The low-I/O experiments used two development binaries that both selected one
missing expert and skipped the additional spin command during covered decode
loads. The first enabled this path directly, the second via `Q4_LOW_IO=1`.
The PR keeps it optional. The default uses full read-ahead and keeps the GPU
awake. A follow-up single-launch sweep on the same suite (at 3.4–3.7 GiB
system swap) tested caps of 1, 2 and 3 without the spin against full
read-ahead with spin: full read-ahead hit 30.96 tok/s (48.62 MB/t,
resume 25.68 ms/cycle), cap 1 hit 29.90 tok/s (30.15 MB/t, resume
21.67 ms/cycle), while caps 2 and 3 fell to 26.75 and 27.50 tok/s (34.59 and
39.43 MB/t, resume 25.58 and 26.23 ms/cycle), keeping cap 1 as the
low-I/O point tested. The order of the reported runs was V2, both low-I/O experiments, V2,
then both PR default runs. Other experiments ran between these launches.

Two launches per configuration are too few to resolve small differences.
Automatic verification width can change between requests, even at temperature
zero. Check `cycles`, memory pressure and the system-wide swap readings in
the CSV before attributing differences to the code. These measurements
exclude startup and measure no energy consumption.

In a separate check with `--verify-rows all`, the final default and
`Q4_LOW_IO=1` builds returned exactly the same answer text as V2 on eight
text prompts and one image prompt. This checks agreement with V2. Two
baseline answers also missed strict formatting requirements (bare JSON
and a number alone), and both builds reproduced those misses.
