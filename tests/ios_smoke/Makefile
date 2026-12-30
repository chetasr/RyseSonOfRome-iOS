FW        = ../../framework
BUILD     = build-ios
PLATFORM  = ios
GAME_EXE  = orig.exe
APP_NAME  = RyseSmoke
APP_DISPLAY = Ryse Smoke
BUNDLE_ID = local.ryse.smoke
GAME_SRC  = game.c
include $(FW)/win64/win64.mk

runtime: $(RT_OBJ) $(GAME_OBJ) $(BUILD)/fw/boot.o
.PHONY: runtime
