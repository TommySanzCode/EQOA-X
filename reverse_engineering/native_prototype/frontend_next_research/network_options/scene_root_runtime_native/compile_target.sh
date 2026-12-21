#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_SCENEROOT_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_SCENEROOT_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/runtime.d -c runtime.cpp -o target/runtime.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/children.d -c children.cpp -o target/children.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/list_order.d -c list_order.cpp -o target/list_order.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/scene_owner.d -c scene_owner.cpp -o target/scene_owner.obj
