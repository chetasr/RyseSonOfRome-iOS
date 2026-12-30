# Ryse Son of Rome (Steam app 302510) recompilation project.
FW        = framework
PYTHON    = .venv/bin/python
GAME_EXE  = orig.exe
APP_NAME  = RyseSonOfRome
BUNDLE_ID = local.ryse.recomp
GAME_SRC  = src/game.c src/ryse_ios.c
NATIVE    = native.txt
PATCHES   = patches.txt
MODULE_EXE = game/Bin64/Ryse.exe

SHA_WRAPPED   = 7e9685d77940dfcdfa0f15529242bf3e2c1bb744b44506720db94c1c4b17a20d
SHA_UNWRAPPED = a1a08590d662320c7a5fc6bec6e1047b35f9397913c247f368e5db19619c719f

-include modules.mk
include $(FW)/win64/win64.mk
