#include <cstdint>
#include <limits>

extern "C" __attribute__((visibility("default")))
int32_t calculate_value(int32_t value) {
    const int64_t result = static_cast<int64_t>(value) * 2 + 10;
    if (result < std::numeric_limits<int32_t>::min() ||
        result > std::numeric_limits<int32_t>::max()) {
        return 0;
    }
    return static_cast<int32_t>(result);
}

extern "C" __attribute__((visibility("default")))
int32_t control_value(int32_t value) {
    return value;
}
