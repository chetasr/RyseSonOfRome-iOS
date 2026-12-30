# Ryse Son of Rome (Steam app 302510) recompilation project.
FW        = framework
PYTHON    = .venv/bin/python
GAME_EXE  = orig.exe
APP_NAME  = RyseSonOfRome
APP_DISPLAY = Ryse: Son of Rome
BUNDLE_ID = local.ryse.recomp
GAME_SRC  = src/game.c src/ryse_ios.c
NATIVE    = native.txt
PATCHES   = patches.txt
MODULE_EXE = game/Bin64/Ryse.exe
D3D11_BACKEND = dxmt
DXMT_DIR = dxmt
DXMT_IOS_BUILD_SCRIPT = scripts/build_dxmt_ios.sh
IOS_MIN = 18.0
IOS_TOUCH_CONTROLS = 1
IOS_APP_FLAGS = --resource build/orig/Ryse.exe=Ryse.exe $(if $(wildcard build/icons/*.png),--icon-dir build/icons)

SHA_WRAPPED   = 7e9685d77940dfcdfa0f15529242bf3e2c1bb744b44506720db94c1c4b17a20d
SHA_UNWRAPPED = a1a08590d662320c7a5fc6bec6e1047b35f9397913c247f368e5db19619c719f

-include modules.mk
include $(FW)/win64/win64.mk
