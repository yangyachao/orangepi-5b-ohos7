# Source from bash or zsh. The SDK and product builds use different tool paths.
export OHOS_ROOT="$HOME/ohos7"
export OPI_WORK="$HOME/opi-fix"
export OPI_TOOLS="$OPI_WORK/scripts/sceneboard"
export OPI_BUILD="$OHOS_ROOT/out/orangepi_5b"
# Previous validated full flash, for reference only. Never use as pack input.
export OPI_RELEASE="$OPI_WORK/v44-guide"
export HDC="$OHOS_ROOT/prebuilts/ohos-sdk/linux/26.0.0/toolchains/hdc"
export OPI_NINJA="$OHOS_ROOT/prebuilts/build-tools/linux-x86/bin/ninja"
