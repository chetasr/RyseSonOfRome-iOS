# Game-code DLLs found by tools/analyze_imports.py, translated with the executable.
# Each module is rebased into the runtime DLL range (0x160000000 + 64 MiB).
MODULES = cryd3dcompilerstub d3dcompiler_46 fmod_event64 fmodex64 nvdxtlibrary
cryd3dcompilerstub_FILE = CryD3DCompilerStub.dll
cryd3dcompilerstub_OPTS = --rebase 160000000
d3dcompiler_46_FILE = d3dcompiler_46.dll
d3dcompiler_46_OPTS = --rebase 160100000
fmod_event64_FILE = fmod_event64.dll
fmod_event64_OPTS = --rebase 160500000
fmodex64_FILE = fmodex64.dll
fmodex64_OPTS = --rebase 160600000
nvdxtlibrary_FILE = nvDXTLibrary.dll
nvdxtlibrary_OPTS = --rebase 160800000
