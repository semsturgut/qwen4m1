# qwen4m1

Run **Qwen4-35B-A3B on a 16 GiB Apple M1 Mac** from your terminal. qwen4m1 streams expert weights from SSD, uses Metal for inference and serves one conversation at a time through a local OpenAI-compatible API.

**30.28 tokens/s on four 512-token coding responses** with Swift IQ2_XXS and vision enabled on the V2 engine. V2 averaged **24.82 tokens/s** across five short-prompt runs. The [latest release](https://github.com/semsturgut/qwen4m1/releases/latest) and installer use **V2 (2.0.0)**. [Compare builds](#benchmarks).

[Quick install](#quick-install) · [Benchmarks](#benchmarks) · [Experiments](m1/EXPERIMENTS.md) · [Roadmap](ROADMAP.md) · [License](LICENSE)

## Quick install

Use **v2.0.0** even if you previously installed a higher-numbered experimental beta. Rerun the installer to switch the CLI to V2. Existing model files are reused. The default quick start uses Unsloth text inference. The Swift measurements below use a separate multimodal setup.

The arm64 package requires macOS 26.4 or later. The installer downloads two SHA-256-verified archives into a temporary directory, installs the engine and pinned Python frontend under `~/.local/share/qwen4m1`, and links the CLI into `~/.local/bin`. It requires no compiler or administrator privileges and leaves shell startup files alone.

```sh
curl -fsSL https://raw.githubusercontent.com/semsturgut/qwen4m1/main/install.sh -o /tmp/qwen4m1-install.sh && sh /tmp/qwen4m1-install.sh
export PATH="$HOME/.local/bin:$PATH"
qwen4m1 --version
```

Review [install.sh](install.sh) before running it. Set `QWEN4M1_PREFIX` to install under another absolute path. Allow about **54 GB for the model files**, plus up to 24 GiB for the persistent cache. Existing matching Hugging Face snapshots are reused.

```sh
qwen4m1 pull
qwen4m1 serve
```

Keep that terminal open. On a 16 GiB Mac, close other local model servers before starting. In another terminal with the CLI on your PATH, run

```sh
qwen4m1 status
qwen4m1 ask "Write a Swift function that merges two sorted arrays."
printf 'Explain binary search in three sentences.' | qwen4m1 ask --max-tokens 128
```

The server uses loopback port 18190. Use the same `--port` argument on the server and client if you change it. Ctrl-C stops the server. Each `ask` is a new request. For multi-turn chat, send a message list through the API.

```sh
curl http://127.0.0.1:18190/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"unsloth/Qwen4-35B-A3B-GGUF:UD-IQ2_XXS","messages":[{"role":"user","content":"Explain a cache hit."}],"temperature":0,"max_tokens":128,"stream":true}'
```

## Swift with images

Use both IQ2_XXS shards from [Swift GGUF](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-GGUF/tree/660ec6cb76afef682697c24d03c331ee2d9c0d05/IQ2_XXS), the same repository’s [BF16 projector](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-GGUF/blob/660ec6cb76afef682697c24d03c331ee2d9c0d05/mmproj-BF16.gguf) and a local [DFlash2 snapshot](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/tree/162f0a55c9d0649a91eaf7d4514df15f6c5c95c8). Set SWIFT_DIR to the directory containing the two shards, MMPROJ to the projector file and DRAFT to the draft directory. Run this instead of the default Unsloth server.

```sh
qwen4m1 serve --model ukisai/Swift-Qwen4-35B-A3B-GGUF:IQ2_XXS \
  --model-dir "$SWIFT_DIR" --mmproj "$MMPROJ" --draft-model "$DRAFT" \
  --offline --host 127.0.0.1 --port 18190 --max-context 131072 \
  --kv-format nvfp4 --default-reasoning-effort off --persistent-cache \
  --cache-dir "$HOME/Library/Caches/qwen4m1-swift" --max-cache-disk 24GiB
```

For a local build from this branch, prefix the serve command with
`Q4_LOW_IO=1` to limit speculative expert reads on a single M1 decode lane.
The default keeps full read-ahead for speed. Both modes load every routed
expert and verify draft tokens on the target. See the
[read-ahead measurements](m1/BENCHMARKS.md#m1-expert-read-ahead) before
choosing the lower-I/O mode.

## Benchmarks

### Swift with images enabled on a 16 GiB M1

V2 is the current release. V3 and 4.2 are historical experiments. The comparisons below use short text prompts with the vision encoder loaded. Each run also checked one image separately. We configured 128K capacity and did not fill that window.

| Swift IQ2_XXS | Mean TPS | Fastest request | Median TTFT | Mean process footprint |
| --- | ---: | ---: | ---: | ---: |
| V2 | **24.82** | **33.68** | **595 ms** | 8.90 GiB |
| V3 | 24.54 | 30.81 | 699 ms | **8.55 GiB** |
| 4.2 beta 2 | 22.66 | 32.96 | 683 ms | 8.60 GiB |

Each row averages five runs of six requests, each generating 96 tokens. V2 had the lowest first-token latency. V3 used less memory and its five throughput results varied least. Removing the round with elevated thermal state puts V3 just ahead of V2. [Five-round data and caveats](m1/BENCHMARKS.md#five-rounds-with-swift-images-enabled)

### V2 vs original Splash-M1 with images enabled

In a separate comparison we matched memory limits and single-request settings on both engines. V2 delivered **7.2% higher throughput and 45.4% lower median TTFT** on Swift. On Unsloth the gains were 2.8% and 38.9%, respectively.

| Model | V2 TPS | Splash TPS | V2 TTFT | Splash TTFT |
| --- | ---: | ---: | ---: | ---: |
| Swift IQ2_XXS | 25.50 | 23.79 | 567 ms | 1,037 ms |
| Unsloth UD-IQ2_XXS | 24.69 | 24.02 | 590 ms | 966 ms |

**When do we see 30 TPS?** V2 reached that speed in 5 of 30 Swift requests in this comparison. All five were the Python word-frequency prompt. Its fastest full answer reached 32.42 TPS. The other five prompts stayed below 30 TPS in every run. [Per-request CSVs](m1/results/cross) · [Measurement method](m1/BENCHMARKS.md#swift-and-unsloth-across-two-multimodal-engines)

### Longer coding responses with Swift and vision enabled

Each build generated four 512-token answers across two launches in reverse order. Both prompts had short inputs. One asked for Python code and the other for SQL examples.

| Build | Pooled TPS | Total time for four requests | Expert reads per token | Mean footprint |
| --- | ---: | ---: | ---: | ---: |
| V2 | **30.28** | **70.66 s** | 51.45 MB | 8.89 GiB |
| V3 | 28.26 | 75.77 s | 47.53 MB | 8.66 GiB |
| 4.2 beta 2 | 27.64 | 77.41 s | **47.20 MB** | **8.54 GiB** |

V2 finished first in both orders. The 4.2 build used about 0.35 GiB less memory and requested 8.3% fewer expert bytes per token. OS caching affects physical disk traffic. Long chat histories and agent sessions still need separate tests. [Prompts and calculations](m1/BENCHMARKS.md#longer-swift-outputs-with-vision-enabled) · [Raw measurements](m1/results/long)

### Earlier text-only results on 4.2 with Swift and Unsloth

**35.40 TPS on the fastest Swift request and 28.90 TPS pooled** on the 16 GiB M1. We ran six short prompts twice per model in opposite orders. The same engine served all three targets with thinking disabled.

| Target | Pooled TPS | Fastest request | Median TTFT | Short answer check |
| --- | ---: | ---: | ---: | ---: |
| Swift IQ2_XXS | **28.90** | **35.40** | 510 ms | 11/12 |
| Unsloth UD-IQ2_XXS | 28.31 | 35.14 | **495 ms** | 10/12 |
| Swift IQ2_S | 22.84 | 29.46 | 689 ms | 8/12 |

Swift IQ2_XXS gained 2.1% in pooled throughput over Unsloth and took about 15 ms longer to return the first visible token. Their first pass was effectively tied. All three passed one tool-call check. Twelve questions cannot establish a general quality ranking. Compare within this table because system load differed from earlier runs.

[Swift setup and methodology](m1/BENCHMARKS.md#swift-and-unsloth-on-the-same-engine) · [Raw results](m1/results/swift)

### Text-only Unsloth on 4.2 and stock Splash-M1

We ran the installed 4.2.0-beta.2 package and stock Splash-M1 in both orders. Each engine answered 12 short requests with 96 output tokens each and zero cached input tokens. Both had a 128K window. Full-window performance remains unmeasured.

| Metric | qwen4m1 | Stock Splash-M1 | Difference |
| --- | ---: | ---: | ---: |
| Fastest request (TPS) | **31.33** | 29.65 | 5.7% faster |
| Pooled decode (TPS) | **25.21** | 23.76 | 6.1% faster |
| Median time to first visible token (TTFT) | **608 ms** | 934 ms | 34.9% lower |
| Highest sampled process footprint | **8.43 GiB** | 9.54 GiB | 11.7% lower |
| Peak Metal allocation | **8.13 GiB** | 8.97 GiB | 9.4% lower |

Memory comes from the second pass only. The two memory figures overlap. TPS measures generated tokens per second after the first visible text. The fastest request averaged 31.33 TPS over a Python coding answer. A separate instrumented source build reached **33.39 TPS** on that prompt and 27.13 TPS pooled.

[First pass](m1/results/english) · [Second pass and memory samples](m1/results/retest) · [Measurement method](m1/BENCHMARKS.md#reverse-order-retest)

### First pass including Unsloth llama.cpp

We tested the installed [beta package](https://github.com/semsturgut/qwen4m1/releases/tag/v4.2.0-beta.2) on an eight-core GPU M1 with 16 GiB of unified memory. Each server ran alone with the same Unsloth UD-IQ2_XXS weights and ISTA BF16 table. After one warmup, each generated 96 tokens for each of six short English prompts. **128K was the configured capacity.** These requests used only short inputs.

| Engine | Pooled tokens/s | Median tokens/s | Median TTFT | qwen4m1 TPS gain | qwen4m1 TTFT reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen4m1 4.2.0-beta.2 | 25.04 | 24.64 | 608.3 ms | Reference | Reference |
| Splash-M1 1.8.0-m1, stock | 24.32 | 25.77 | 928.9 ms | +3.0% | +34.5% |
| Unsloth llama.cpp b13146-mix-b2e591c | 4.99 | 5.15 | 5711.8 ms | +401.5% | +89.4% |

Pooled throughput divides all timed tokens by total decode time. TTFT measures time to first visible text after startup. The last two columns compare the beta with each baseline. This single pass includes differences in draft models, KV formats and memory placement. Stock Splash-M1 had a higher median request rate. The beta finished the combined decode work sooner. Small gaps can change with system load or run order.

[Raw measurements](m1/results/english) · [Commands and settings](m1/BENCHMARKS.md)

The tuned Splash-M1 profile failed to start on three attempts under memory pressure. Unsloth ran at roughly one fifth of the beta's speed in this pass and was faster in earlier tests. See the run notes before extrapolating these results.

In a separate [quality check](m1/tests/quality.py), the beta answered 10 of 12 questions correctly. It missed a Python slice and a production-rate problem. The required tool call passed. Only the beta ran this check.

### Historical comparison on Apple M1

Apple M1, eight GPU cores, 16 GiB unified memory. Each engine ran separately using the same Unsloth UD-IQ2_XXS target and BF16 table, 131,072-token capacity, one warmup, six short English and Turkish prompts, 96 generated tokens per request, temperature zero and thinking off. The following numbers are **request medians from the earlier V2 build**. They describe short prompts with no input reuse.

| Engine | Decode tokens/s | First visible token | V2 speed advantage |
| --- | ---: | ---: | ---: |
| qwen4m1 V2 | 24.61 | 493 ms | Reference |
| Splash-M1 1.8.0-m1, stock settings | 21.99 | 952 ms | 11.9% |
| Splash-M1, one request and 96 MiB PLE | 23.61 | 683 ms | 4.3% |
| Unsloth llama.cpp b13146-mix-b2e591c | 10.96 | 3,141 ms | 2.25× |
| llama.cpp b13171 | 9.65 | 3,483 ms | 2.55× |

[Historical measurements](m1/results/legacy-engines.csv) · [192-token runs](m1/results/scores.csv)

Unsloth supplies the GGUF used by every row. Its llama.cpp fork is a separate inference engine. The llama.cpp runs used two MTP draft tokens, Q4_0 KV and CPU experts in the first 14 layers after full GPU placement ran out of memory. The Splash family used DFlash2 and NVFP4 KV. The numbers compare working configurations on this Mac. They do not isolate a single kernel or measure a full 128K prompt.

With the longer historical workload, TPS85 delivered 24.50 pooled tokens/s against 23.40 for V2. Median request speeds were 24.37 and 24.94 respectively. Individual requests can favor either profile. The public test suite now uses English throughout. [Reproduce the four-engine comparison](m1/BENCHMARKS.md).

## How it works

- **Model layout.** The [Unsloth target](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), [ISTA BF16 n-gram table](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) and [RadixArk DFlash2 draft](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) are pinned in [m1/ud.py](m1/ud.py). Two local links pair the target with the table. Model licenses apply separately.
- **Memory.** A 64 MiB row cache serves a roughly 41 GB table. The engine budget is 10,400 MiB, with automatic weight placement, NVFP4 KV, BF16 state and a 131,072-token window. Memory pressure and swap can still affect speed.
- **Decode.** The target verifies draft tokens. V2 selects verification width using its learned cost model. The experimental TPS85 override and two-row kernel belong to the archived beta.
- **Scope.** This profile targets one text request at a time. Structured output and tool calling are available through the API. The model can still return incorrect code and arithmetic.

## Build from source

Use Xcode with the Metal toolchain and the [Splash-M1 1.8.0-m1 frontend](https://github.com/paperniuk/splash/releases/tag/1.8.0-m1). The binary installer supplies a copy of that frontend. For an existing standalone Splash-M1 installation the launcher also checks its standard Application Support directory.

```sh
git clone https://github.com/semsturgut/qwen4m1.git
cd qwen4m1
make -j4
export SPLASH_M1_RELEASE="$HOME/.local/share/qwen4m1/v2.0.0/frontend"
./qwen4m1 --version
sh m1/tests/verify-m1.sh
```

## Credits

qwen4m1 is an independent Apache-2.0 fork of [Splash-M1](https://github.com/paperniuk/splash/tree/353e4daf44f681482a5d77e111e95aaf53284230), based on [Inco Splash](https://github.com/incoai/splash). The upstream projects provide the engine, Apple7/8 support, expert streaming, persistent caching and draft verification. Our changes focus on single-request memory use, prompt reuse, per-layer prefetch, verification policy, IQ2_XXS Metal paths and the CLI. See [upstream documentation](UPSTREAM.md) and [third-party notices](THIRD_PARTY_NOTICES).
