# qwen4m1 modifications

The following files differ from the Splash-M1 base at 353e4da. The fork changes single-lane prefill, slot reuse, draft selection, Metal kernels and runtime measurements. See README.md for the CLI and ROADMAP.md for experiments.

- dev/tests/engine/ragged_scheduler_test.cpp
- dev/tests/engine/slot_recycler_test.cpp
- runtime/engine/Scheduler.cpp
- runtime/engine/StreamedMemoryPlan.hpp
- runtime/metal/MetalBackend.mm
- runtime/metal/kernels/common/quant_formats.h
- runtime/metal/kernels/shared/moe_gguf_mma.metal
- runtime/model/ExpertStore.cpp
- runtime/model/Qwen4Steps.cpp
- runtime/model/QwenTarget.hpp
- runtime/model/Runtime.cpp
- runtime/model/RuntimeArenas.cpp
- runtime/model/RuntimeArenas.hpp
- runtime/model/SlotRecycler.cpp
- runtime/model/SlotRecycler.hpp
- runtime/model/StepCosts.cpp
- runtime/ops/MoE.cpp
