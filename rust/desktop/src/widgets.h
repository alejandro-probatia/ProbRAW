#pragma once
#include "rust/cxx.h"
#include <cstdint>

namespace probraw {
struct Editor;
struct Frame;
Frame browser_rgb(rust::Str);
struct Startup;
std::int32_t run(Editor&, const Startup&, rust::Slice<const std::uint8_t>, rust::Str);
}
