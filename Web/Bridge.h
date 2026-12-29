#pragma once
// One C entry point per operation. The native parity harness calls the very same functions.
#if defined(__wasm__)
#define AF_EXPORT(Name) extern "C" __attribute__((export_name(#Name)))
#else
#define AF_EXPORT(Name) extern "C"
#endif
