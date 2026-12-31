// iOS-specific runtime setup for Ryse. Missing-import shims that are genuinely
// Ryse-specific belong here; general Windows APIs belong in the framework.
#include "rt.h"
#include <stdlib.h>

#define E_NOTIMPL 0x80004001u

// Ryse imports three D3DX11 helpers (texture load/save paths). Fail loudly and
// return a real failure instead of the weak unimpl_import stub's S_OK.
void I_d3dx11_42_dll_D3DX11CreateTextureFromMemory(CPU *c) {
    static int logs;
    uint64_t texture_out = AN(5);
    uint64_t result_out = AN(6);
    if (texture_out)
        wr64(texture_out, 0);
    if (result_out)
        wr32(result_out, 0x80004001u);
    if (logs++ < 4)
        rt_log("[d3dx11] D3DX11CreateTextureFromMemory called; not implemented\n");
    RET(E_NOTIMPL);
}
void I_d3dx11_42_dll_D3DX11LoadTextureFromTexture(CPU *c) {
    static int logs;
    if (logs++ < 4)
        rt_log("[d3dx11] D3DX11LoadTextureFromTexture called; not implemented\n");
    RET(E_NOTIMPL);
}
void I_d3dx11_42_dll_D3DX11SaveTextureToFileA(CPU *c) {
    static int logs;
    if (logs++ < 4)
        rt_log("[d3dx11] D3DX11SaveTextureToFileA called; not implemented\n");
    RET(E_NOTIMPL);
}

// CryEngine's AVI_Reader takes this path for any AVI movie. Fail at open
// instead of the weak stub's S_OK so the engine skips missing video cleanly.
void I_avifil32_dll_AVIFileInit(CPU *c) {
    (void)c;
}
void I_avifil32_dll_AVIFileOpenA(CPU *c) {
    static int logs;
    if (A0)
        wr64(A0, 0);
    if (logs++ < 4)
        rt_log("[avifile] AVIFileOpenA(%s): not implemented\n", A1 ? (const char *)PTR(A1) : "(null)");
    RET(0x80004005u);
}
void I_avifil32_dll_AVIFileGetStream(CPU *c) {
    if (A1)
        wr64(A1, 0);
    RET(0x80004005u);
}
void I_avifil32_dll_AVIFileRelease(CPU *c) {
    (void)c;
    RET(0);
}
void I_avifil32_dll_AVIStreamInfoA(CPU *c) {
    RET(0x80004005u);
}
void I_avifil32_dll_AVIStreamGetFrameOpen(CPU *c) {
    (void)c;
    RET(0);
}
void I_avifil32_dll_AVIStreamGetFrame(CPU *c) {
    (void)c;
    RET(0);
}
void I_avifil32_dll_AVIStreamGetFrameClose(CPU *c) {
    (void)c;
}
void I_avifil32_dll_AVIStreamRelease(CPU *c) {
    (void)c;
    RET(0);
}

__attribute__((constructor))
static void ryse_ios_init(void) {
#ifdef RYSE_DEBUG
    setenv("RT_STRICT", "1", 0);
    setenv("DXMT_LOG_LEVEL", "info", 0);
#endif
}
