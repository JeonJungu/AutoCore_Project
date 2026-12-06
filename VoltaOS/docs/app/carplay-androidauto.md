# CarPlay / Android Auto

Open **CarPlay / Android Auto** for both phones. VoltaOS selects CarPlay when
the connected Bluetooth device advertises the iPhone accessory service.
Otherwise, the existing Android Auto receiver looks for a phone on the
configured transport. With **Automatic** and an OpenXPlay configuration,
it looks for Android Auto over USB. Use **Use CarPlay** on the waiting
screen if the Bluetooth service has not been detected.

## Wireless CarPlay with OpenXPlay Relay

OpenXPlay Relay runs on Raspberry Pi OS. It handles the iPhone's Bluetooth
and Wi-Fi connection and passes the compressed video to its browser
receiver. VoltaOS opens that receiver in an embedded Chromium window only
while the CarPlay view is open. Chromium decodes the video and forwards
touch through the receiver page.

1. Set up the ARM64 Linux relay on the Pi using the
   [OpenXPlay Linux guide](https://openxplay.org/en/linux-devices). Set the
   output to **Browser** so the Pi's built-in Wi-Fi can serve the wireless
   CarPlay connection. The relay needs an authorized CarPlay accessory
   identity. Set up pairing through the relay's admin page.
2. Install Chromium if it is missing. Add the **head-unit** HTTPS address
   shown by the relay to `$XDG_CONFIG_HOME/voltaos/diplay/launcher.ini`
   (usually `~/.config/voltaos/diplay/launcher.ini`). Use an address whose
   certificate Chromium trusts, for example through
   [OpenXPlay Trusted HTTPS](https://openxplay.org/en/trusted-https).

   ```ini
   [OpenXPlay]
   url=https://carplay.example.com:8443/
   ```

3. Restart VoltaOS and open **CarPlay / Android Auto** in the app drawer. Start
   with H.264 at up to 720p and 30 frames per second in the relay's screen
   settings, then check video, sound and touch with your iPhone.

Keep the relay accessible from the Pi after it brings up its hotspot. The
config above selects OpenXPlay for CarPlay. Remove the
`[OpenXPlay]` section to select the DiPlay backend below.

## DiPlay-based wireless CarPlay on Linux

VoltaOS shows **Wireless CarPlay** in the app drawer when the separately
built backend and a local deployment configuration are present. Connecting
uses the Pi's own Bluetooth and NetworkManager Wi-Fi interface.

Put the deployment files under `$XDG_CONFIG_HOME/voltaos/diplay` (or
`~/.config/voltaos/diplay`) and set the following values in `launcher.ini`.
Paths can be absolute or relative to that directory.

```ini
[General]
java=/path/to/jdk/bin/java
device=/org/bluez/hci0/dev_00_00_00_00_00_00
backend=diplay-link-check.jar
identity=identity.properties
provider=provider.jar
endpoint=endpoint.properties
bcprov=bcprov.jar
jmdns=jmdns.jar
slf4j=slf4j-api.jar
```

The device must be the BlueZ object path of the paired iPhone. Build the
backend with `scripts/build-diplay-link-check.sh`. The provider must supply
an authorized CarPlay authenticator. `identity.properties` contains the
device identity and Bluetooth address. `endpoint.properties` contains
the Wi-Fi SSID, passphrase, interface, channel, display size and AirPlay
endpoint settings and must be readable only by its owner. NetworkManager
must permit the VoltaOS session to activate a protected access point.

For a provisioned MFi v3 software identity, omit the provider JAR and
place `software-signer.properties` next to `identity.properties`. The
settings are `keyStore` (the authorized PKCS#12 keystore), `alias`,
`certificateBundle` (the issued accessory certificate bundle), and
`passwordFile` (one ASCII line). Use owner-only file permissions.
The local self-check verifies the key and certificate match. An iPhone
must still accept the identity before VoltaOS starts projection.

## Carlinkit dongle

The phone is shown inside the UI (video, audio and touch) through a **Carlinkit dongle** plugged into
a USB port. No keys, no Python service: the main program does the work.

**Requirements:** Carlinkit dongle, `libusb-1.0-0`. More details
in [Hardware](../hardware.md#carplay--android-auto-dongle).

## How to connect

1. Plug the dongle into a USB port of the PC.
2. Turn on **Bluetooth** on the phone and connect it to the dongle (it appears as a Bluetooth device on the
   phone). CarPlay or Android Auto start by themselves.
3. Open the **CarPlay / Android Auto** app from the drawer.

The states you see: *Starting the dongle…* → *Connect your phone* → *Connecting to …* → the phone's video.
If the dongle is not connected, *Dongle not available · Plug in the USB dongle* appears.

## Small panel and full screen

The app opens in the right-hand panel and can go **full screen**. The phone's video is always
16:9: in the small panel and in full screen you can choose how to fit it (see below).

## Settings

In [Settings › CarPlay / Android Auto](../settings/carplay-android-auto.md): theme, fit
(*Automatic* or *Fill*), resolution (480p / 720p / 1080p), density (DPI) and **Reconnect the phone**.
Resolution and DPI apply on reconnection, which starts by itself when you change them.

## Android Auto without a dongle

VoltaOS has a native Android Auto receiver that can use the Pi's USB port. Choose **Automatic**
with an OpenXPlay configuration, or explicitly choose **Android Auto: USB cable** in
[Settings › CarPlay / Android Auto › Connection](../settings/carplay-android-auto.md). The video, audio,
microphone and touch use the same screen and settings as the dongle.

### With a USB cable

1. Install the **Android Auto** app on the phone (it is built in on recent Android versions).
2. Install the USB permission rule once, so Volta OS may talk to the phone:
   ```bash
   sudo cp packaging/51-volta-android-auto.rules /etc/udev/rules.d/
   sudo udevadm control --reload && sudo udevadm trigger
   ```
   (with the AppImage, take the file from the repository). Then unplug and plug the phone again. If it
   still says *Cannot reach the phone*, use a wider rule: `SUBSYSTEM=="usb", TAG+="uaccess"`.
3. Plug the phone into a USB port with a **data** cable and open the app. The phone switches itself to
   accessory mode. Projection starts once the phone accepts the head unit's TLS identity.

**USB tethering and this mode use the same cable**: when the phone switches to Android Auto the USB
tethering (internet through the phone) drops. If your computer gets its internet that way, expect to
lose it while Android Auto is running.

### Over Wi-Fi

The protocol side is ready: Volta OS waits for the phone on TCP port 5288. What is **not done yet** is
the step that makes the phone connect by itself (the Bluetooth handshake that hands it the Wi-Fi name and
password, and the Wi-Fi network created by the computer), so for now this mode does not connect on its
own. It will need Bluetooth and a Wi-Fi adapter that can act as an access point.

### The certificate

Native Android Auto requires a head-unit certificate and its matching private key for TLS.
VoltaOS can include an identity at build time when both files are available. It also looks for
`headunit.crt` and `headunit.key` in `~/.local/share/volta_os/`.

### If something does not work

Start Volta OS from a terminal: lines starting with `[AA` tell where it stops (`VOLTA_AA_TRACE=1` prints every
message). Attach them to your [issue](https://github.com/Omardigio/VoltaOS/issues).
