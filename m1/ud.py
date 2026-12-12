"""Use the Unsloth target with an existing, full precision Qwen4 n-gram table.
Keep links outside both Hub-managed snapshots. No downloads during startup.
"""

import os
from pathlib import Path

MODEL = "unsloth/Qwen4-35B-A3B-GGUF:UD-IQ2_XXS"
REVISION = "3260a77d6f04ad2a5b227b1915b6a1d148140fad"
SHA = "a3279790ac5ed52479275f9d7877f473f98261620541184d51a46d4414e2cc3b"
XET = "a81cb1fda88b5be551f7d74a9709597fc6788ff68b4ff81a3c7f608a269efa44"
HUB = Path(os.getenv("HF_HUB_CACHE", Path(os.getenv("HF_HOME", Path.home() / ".cache/huggingface")) / "hub")).expanduser()
MAIN = (
    HUB
    / "models--unsloth--Qwen4-35B-A3B-GGUF/snapshots"
    / REVISION
    / "UD-IQ2_XXS/Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf"
)
TABLE = (
    HUB
    / "models--ISTA-DASLab--Qwen4-35B-A3B-GSQ-RCO-GGUF/snapshots/44ffdcf79f095f919c39039aec829d7591813fe9/ngram/Qwen4-35B-A3B-ngram-BF16.gguf"
)
DRAFT = (
    HUB
    / "models--RadixArk--Qwen4-35B-A3B-Dflash2/snapshots/162f0a55c9d0649a91eaf7d4514df15f6c5c95c8"
)
TARGET = Path.home() / "Library/Application Support/Splash-M1/qwen4-m1-ud-iq2"


def prepare():
    for p in (MAIN, TABLE, DRAFT / "model.safetensors", DRAFT / "config.json"):
        if not p.is_file():
            raise FileNotFoundError(p)
    # The Hub's global blob store may index the final link by Xet hash.
    if (
        TABLE.stat().st_size != 40960917696
        or MAIN.stat().st_size != 11876524128
        or MAIN.resolve().name not in (SHA, XET)
    ):
        raise ValueError("Unexpected model file size or cache identifier. Run qwen4m1 pull.")
    TARGET.mkdir(parents=True, exist_ok=True)
    for n, src in enumerate([MAIN, TABLE], 1):
        dest = TARGET / f"Qwen4-35B-A3B-UD-IQ2_XXS-{n:05d}-of-00002.gguf"
        if not dest.is_symlink():
            dest.symlink_to(src)
        if not dest.samefile(src):
            raise RuntimeError(str(dest))
    return TARGET


def local_args(command):
    result = list(command)
    result[result.index("--model") + 1] = MODEL
    result[result.index("--draft-model") + 1] = str(DRAFT)
    result.extend(["--model-dir", str(prepare())])
    return result


def pull():
    """Fetch only the two weight files and the pinned draft snapshot."""
    from huggingface_hub import hf_hub_download, snapshot_download
    print("The first download needs about 54 GB of free space.", flush=True)
    for repo, target in [("unsloth/Qwen4-35B-A3B-GGUF", MAIN),
                         ("ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF", TABLE)]:
        revision = target.parents[1]
        hf_hub_download(repo, target.relative_to(revision).as_posix(),
                        revision=revision.name, cache_dir=HUB)
    snapshot_download("RadixArk/Qwen4-35B-A3B-Dflash2", revision=DRAFT.name, cache_dir=HUB)
    prepare()
    print("Ready. Start the server with qwen4m1 serve.")
