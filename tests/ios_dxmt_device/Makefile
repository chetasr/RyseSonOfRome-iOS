FW        = ../../third_party/framework
BUILD     = ../../build/tests/ios_dxmt_device
DXMT      = ../../third_party/dxmt
DXMT_STAGE = ../../build/ios/dxmt
SDK       ?= $(shell ls -d $(HOME)/.swiftpm/swift-sdks/darwin.artifactbundle/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS*.sdk | sort | tail -1)
LD64      ?= $(shell for p in $(HOME)/.swiftpm/swift-sdks/darwin.artifactbundle/toolset/bin/orig/ld64.lld $(HOME)/.swiftpm/swift-sdks/darwin.artifactbundle/toolset/bin/ld64.lld; do [ -x "$$p" ] && { echo "$$p"; break; }; done)
TARGET     = -target arm64-apple-ios18.0 -isysroot $(SDK)
CFLAGS     = -O1 -g $(TARGET) -DHOST_IOS -Wno-unused-variable -Wno-unused-but-set-variable -Wno-unused-label \
             -I$(FW)/win64/runtime -I$(FW) -I$(FW)/third_party/vulkan/include \
             -isystem $(DXMT)/include/native/windows -isystem $(DXMT)/include/native/directx
LDFLAGS    = $(TARGET) --ld-path=$(LD64) -mlinker-version=950 -Wl,-export_dynamic \
             -framework Foundation -framework UIKit -framework QuartzCore -framework Metal -framework MetalFX \
             -framework CoreGraphics -framework CoreFoundation -framework ColorSync -framework IOSurface \
             -framework Security -framework UniformTypeIdentifiers -framework AudioToolbox -framework AVFAudio \
             -lsqlite3 -lobjc -lc++
LLVM_LIBS  = $(shell grep '^/' $(DXMT_STAGE)/link.txt 2>/dev/null)
APP_NAME   = RyseDxmtDevice
APP_DISPLAY= Ryse DXMT Device
BUNDLE_ID  = local.ryse.dxmtdevice

all: $(BUILD)/$(APP_NAME).app

$(BUILD)/d3d11_thunks.h: $(FW)/win64/tools/gen_d3d11.py $(DXMT)/include/native/directx/d3d11.h
	@mkdir -p $(dir $@)
	python3 $(FW)/win64/tools/gen_d3d11.py $(DXMT)/include/native/directx $@

$(BUILD)/d3d11_dxmt.o: $(FW)/win64/runtime/optional/d3d11_dxmt.c $(BUILD)/d3d11_thunks.h
	@mkdir -p $(dir $@)
	clang $(CFLAGS) -I$(BUILD) -c $< -o $@

$(BUILD)/bridge_test_ios.o: bridge_test_ios.c
	@mkdir -p $(dir $@)
	clang $(CFLAGS) -c $< -o $@

$(BUILD)/main.o: main.m
	@mkdir -p $(dir $@)
	clang $(CFLAGS) -fobjc-arc -c $< -o $@

$(BUILD)/boot: $(BUILD)/d3d11_dxmt.o $(BUILD)/bridge_test_ios.o $(BUILD)/main.o | $(DXMT_STAGE)/libdxmt_ios.a
	clang $(LDFLAGS) $(BUILD)/d3d11_dxmt.o $(BUILD)/bridge_test_ios.o $(BUILD)/main.o -Wl,-force_load,$(DXMT_STAGE)/libdxmt_ios.a $(LLVM_LIBS) -o $@

$(BUILD)/$(APP_NAME).app: $(BUILD)/boot
	python3 $(FW)/tools/make_ios_app.py $(BUILD)/boot "$(BUILD)/$(APP_NAME).app" --name "$(APP_NAME)" \
	    --display-name "$(APP_DISPLAY)" --bundle-id $(BUNDLE_ID) --platform ios --min-ios 18.0

clean:
	rm -rf $(BUILD)
.PHONY: all clean
