# qwen4m1 2.0.0

V2 is the current release. The CLI retains pull, serve, ask, status and local Swift support. The native engine matches the V2 build used in the multimodal comparisons. The experimental 4.x builds remain available as prereleases.

## Native changes from Splash-M1 353e4daf

- dev/tests/engine/ragged_scheduler_test.cpp
- dev/tests/engine/slot_recycler_test.cpp
- runtime/engine/Scheduler.cpp
- runtime/model/ExpertStore.cpp
- runtime/model/Qwen4Steps.cpp
- runtime/model/QwenTarget.hpp
- runtime/model/Runtime.cpp
- runtime/model/RuntimeArenas.cpp
- runtime/model/RuntimeArenas.hpp
- runtime/model/SlotRecycler.cpp
- runtime/model/SlotRecycler.hpp
- runtime/model/StepCosts.cpp
