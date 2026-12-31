FW        = ../../third_party/framework
BUILD     = ../../build/tests/ios_smoke
PLATFORM  = ios
GAME_EXE  = ../../build/orig/Ryse.exe
APP_NAME  = RyseSmoke
APP_DISPLAY = Ryse Smoke
BUNDLE_ID = local.ryse.smoke
GAME_SRC  = game.c
include $(FW)/win64/win64.mk

runtime: $(RT_OBJ) $(GAME_OBJ) $(BUILD)/fw/boot.o
.PHONY: runtime
