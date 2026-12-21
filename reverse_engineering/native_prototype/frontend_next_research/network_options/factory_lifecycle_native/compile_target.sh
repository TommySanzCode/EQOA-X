#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${FACTORY_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${FACTORY_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/factory.d -c factory.cpp -o target/factory.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/properties.d -c ../widget_properties_native/properties.cpp -o target/properties.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/children.d -c children.cpp -o target/children.obj
