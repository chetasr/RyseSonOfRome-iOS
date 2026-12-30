// iOS-specific runtime setup for Ryse. Missing-import shims that are genuinely
// Ryse-specific belong here; general Windows APIs belong in the framework.
#include <stdlib.h>

__attribute__((constructor))
static void ryse_ios_init(void) {
#ifdef RYSE_DEBUG
    setenv("RT_STRICT", "1", 0);
    setenv("DXMT_LOG_LEVEL", "info", 0);
#endif
}
