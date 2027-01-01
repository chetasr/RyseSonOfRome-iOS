# Ryse Son of Rome (Steam app 302510) recompilation project.
FW        = third_party/framework
PYTHON    = .venv/bin/python
GAME_EXE  = build/orig/Ryse.exe
APP_NAME  = RyseSonOfRome
APP_DISPLAY = Ryse: Son of Rome
BUNDLE_ID = local.ryse.recomp
GAME_SRC  = src/game.c src/ryse_ios.c
MODULE_EXE = local/game/Bin64/Ryse.exe
MODULE_LINK_DIR = build/orig
MODULE_GEN_DIR  = build/gen
BUILD     ?= build/ios
# Fast iOS configuration (measured): live-register translation, -O3, relaxed FP/vector memory ordering.
GEN_DIR   = build/gen_live
RECOMP_LIVE_REGS = 1
GEN_CFLAGS = -O3 -g -fno-strict-aliasing -DRT_RELAX_FP $(TARGET_FLAGS) $(GEN_WARN) -I$(W64)/runtime
ifeq ($(PLATFORM),ios)
GEN_CFLAGS += -mcpu=apple-a18
endif
D3D11_BACKEND = dxmt
DXMT_DIR = third_party/dxmt
DXMT_IOS_BUILD_SCRIPT = scripts/build_dxmt_ios.sh
DXMT_IOS_HEADERS = resources/dxmt-generated-ios
DXMT_IOS_LLVM = third_party/llvm-ios-install
IOS_MIN = 18.0
IOS_TOUCH_CONTROLS = 1
IOS_APP_FLAGS = --resource build/orig/Ryse.exe=Ryse.exe $(if $(wildcard build/icons/*.png),--icon-dir build/icons)

SHA_WRAPPED   = 7e9685d77940dfcdfa0f15529242bf3e2c1bb744b44506720db94c1c4b17a20d
SHA_UNWRAPPED = a1a08590d662320c7a5fc6bec6e1047b35f9397913c247f368e5db19619c719f

-include config/modules.mk
include $(FW)/win64/win64.mk
