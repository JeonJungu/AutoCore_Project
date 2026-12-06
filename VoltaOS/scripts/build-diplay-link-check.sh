#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    echo "Usage: BCPROV_JAR=/path/to/bcprov.jar JMDNS_JAR=/path/to/jmdns.jar bash $0 <DiPlay checkout> <output.jar>" >&2
    exit 2
fi
: "${BCPROV_JAR:?Set BCPROV_JAR to the local Bouncy Castle provider JAR}"
: "${JMDNS_JAR:?Set JMDNS_JAR to the local JmDNS JAR}"

upstream_commit=bf1238ee49dde1f23dd0b8ced1f46893107095f8
upstream_src=shared/src/main/java/com/shilapi/xcertplay
volta=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temporary=$(mktemp -d)
trap 'rm -rf -- "$temporary"' EXIT

# Extract only the Android-independent link sources from the pinned GPL-3.0 commit.
transport=(
    BlockingDuplexByteStream I2cTransport Iap2ControlDeadline Iap2CsmChannel Iap2FileTransferReceiver
    Iap2IdentificationClient Iap2LinkChannel Iap2LinkEngine Iap2LocationClient
    Iap2RxLog Iap2VehicleStatus Iap2WiredControlClient Iap2WirelessControlClient
)
paths=("$upstream_src/iap2" "$upstream_src/airplay" "$upstream_src/compat/Base64Compat.kt"
       "$upstream_src/media/TouchLatencyProbe.kt"
       "$upstream_src/mfi/MfiAuthenticationClient.kt" "$upstream_src/mfi/Iap2MfiAuthenticationClient.kt")
for name in "${transport[@]}"; do
    paths+=("$upstream_src/transport/$name.kt")
done
git -C "$1" archive "$upstream_commit" -- "${paths[@]}" | tar -xf - -C "$temporary"
# The shared identification code references an exception declared in Android's USB driver.
# Its readiness failures are timeouts on Linux too.
sed -i 's/IphoneUsbException::class/java.net.SocketTimeoutException::class/g;
        s/IphoneUsbException\.TimedOut(/java.net.SocketTimeoutException(/g' \
    "$temporary/$upstream_src/transport/"{Iap2IdentificationClient,Iap2WiredControlClient,Iap2WirelessControlClient}.kt
sed -i '/^import android\.os\.Build$/d; s/Build\.VERSION\.SDK_INT >= 31/false/g' \
    "$temporary/$upstream_src/airplay/AirPlayCrypto.kt"
sed -i '/android\.os\.Process.setThreadPriority/d' "$temporary/$upstream_src/airplay/AudioStream.kt"
sed -i 's/private val n = BigInteger(N_HEX, 16)/private val n by lazy { BigInteger(N_HEX, 16) }/' \
    "$temporary/$upstream_src/airplay/Srp6a.kt"
mapfile -d '' sources < <(find "$temporary/$upstream_src" -type f -name '*.kt' \
    ! -name CarPlayMediaButton.kt ! -name ClusterBackgroundSettings.kt \
    ! -name ClusterPlayerSettings.kt ! -name ClusterSpeedometerArtworkSettings.kt -print0)
"${KOTLINC:-kotlinc}" -jvm-target 17 -classpath "$BCPROV_JAR:$JMDNS_JAR" -include-runtime "${sources[@]}" \
    "$volta/src/carlink/diplay/LinuxIap2Stream.kt" "$volta/src/carlink/diplay/Iap2LinkCheck.kt" \
    "$volta/src/carlink/diplay/AccessoryAuthentication.kt" "$volta/src/carlink/diplay/LinuxAirPlayReceiver.kt" \
    "$volta/src/carlink/diplay/JvmAirPlayLog.kt" "$volta/src/carlink/diplay/JvmTcpLiveness.kt" \
    "$volta/src/carlink/diplay/VideoMediaSink.kt" "$volta/src/carlink/diplay/AirPlayPairingState.kt" \
    "$volta/src/carlink/diplay/PlaybackLifetime.kt" "$volta/src/carlink/diplay/LinuxCarPlayDiscovery.kt" \
    "$volta/src/carlink/diplay/KeyStoreMfiAuthenticator.kt" -d "$2"
