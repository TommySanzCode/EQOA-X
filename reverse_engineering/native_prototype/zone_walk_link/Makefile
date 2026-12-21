XBE_TITLE = EQOA\ Room\ Walk\ ZWL1-20260914-D
SRCS = $(CURDIR)/main.c $(CURDIR)/walk_bridge.cpp $(CURDIR)/inputs.cpp $(CURDIR)/zone_data.cpp
SHADER_OBJS = base.inl vs.inl ps.inl
NXDK_SDL = y
CFLAGS += -O2 -ffp-contract=off -msse -mfpmath=sse -Wall -Wextra -Werror -Wno-unused-parameter -Wno-unused-const-variable -Wno-unused-function
CXXFLAGS += -std=c++17 -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -fno-exceptions -fno-rtti -Wall -Wextra -Werror -Wno-misleading-indentation
LDFLAGS += -map:$(CURDIR)/main.map
include $(NXDK_DIR)/Makefile
