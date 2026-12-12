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
