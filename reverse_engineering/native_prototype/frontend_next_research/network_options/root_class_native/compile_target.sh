#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_ROOTCLASS_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_ROOTCLASS_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/root.d -c root.cpp -o target/root.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/factory.d -c factory.cpp -o target/factory.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/root_properties.d -c root_properties.cpp -o target/root_properties.obj
