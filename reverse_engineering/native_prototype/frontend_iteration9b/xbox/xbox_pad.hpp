#ifndef EQOA_FRONTEND_RUNTIME_XBOX_PAD_HPP
#define EQOA_FRONTEND_RUNTIME_XBOX_PAD_HPP
#include "platform_input.hpp"
namespace eqoa_runtime_xbox {
void pad_initialize();
void pad_poll();
bool pad_read(eqoa_frontend::OriginalPadSample&);
bool pad_connected();
void pad_shutdown();
}
#endif
