XBE_TITLE = Frontiers\ Mesh\ Diagnostic
SRCS = $(CURDIR)/main.c $(CURDIR)/math3d.c $(CURDIR)/collision_bridge.cpp $(CURDIR)/sphere_bridge.cpp
SHADER_OBJS = ps.inl vs.inl base.inl
NXDK_SDL = y
CFLAGS += -O2 -ffp-contract=off -msse -mfpmath=sse
CXXFLAGS += -std=c++17 -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -fno-exceptions -fno-rtti
# The bridge uses header-only scalar facilities; no C++ runtime library needed.
include $(NXDK_DIR)/Makefile
