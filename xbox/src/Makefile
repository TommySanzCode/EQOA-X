XBE_TITLE = EQOA\ Frontiers
SRCS = $(wildcard $(CURDIR)/*.c) $(wildcard $(CURDIR)/*.cpp)
SHADER_OBJS = base.inl vs.inl
NXDK_SDL = y
NXDK_NET = y
EQOA_AC97_ANALOG_ONLY ?= 1
CFLAGS += -DEQOA_AC97_ANALOG_ONLY=$(EQOA_AC97_ANALOG_ONLY)
$(CURDIR)/fast_memory.obj: CFLAGS += -fno-builtin
COMMON = -DXBOX -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -Wall -Wextra -Wno-unused-parameter -Wno-unused-const-variable -Wno-unused-function -I$(ZONE_DIR)
CFLAGS += $(COMMON) -std=gnu11 -I$(CURDIR) -DBR_RDRAND=0 -DBR_USE_WIN32_RAND=0 -DBR_USE_WIN32_TIME=0 -DBR_AES_X86NI=0 -DBR_SSE2=0
CXXFLAGS += $(COMMON) -std=c++17 -fno-exceptions -fno-rtti -Wno-misleading-indentation
LDFLAGS += -map:$(CURDIR)/main.map $(CURDIR)/network.lib
ifeq ($(FRONTIERS_BOOT_TRACE),1)
CFLAGS += -DFRONTIERS_BOOT_TRACE
LDFLAGS += -entry:frontiers_entry
endif
$(CURDIR)/frontiers_display.obj: CFLAGS += -I$(NXDK_DIR)/lib/pbkit
include $(NXDK_DIR)/Makefile
