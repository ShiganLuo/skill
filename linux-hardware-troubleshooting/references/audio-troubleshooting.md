# Linux Audio Troubleshooting

## Diagnostic Workflow

Run these in order to gather evidence before proposing fixes:

```bash
# 1. List capture hardware
arecord -l

# 2. List PulseAudio/PipeWire sources (should show mic input, not just monitor)
pactl list sources short

# 3. List ALSA cards
cat /proc/asound/cards

# 4. Check ALSA mixer state for the relevant card
amixer -c <N> contents

# 5. Analyze HDA codec pin configuration (the critical step)
cat /proc/asound/card<N>/codec#0 | grep -B2 -A15 "Node 0x"
```

## Key Indicators

- **pactl sources only shows `.monitor`** = no mic input source recognized at all
- **`Mic Jack: off` in amixer** = external mic jack not detected
- **Pin Default `0x411111f0`** = [N/A] disabled pin (generic fallback)
- **Pin Default `0x90xxxxxx`** = [Fixed] internal device (usually working)
- **Pin Default `0x03xxxxxx`** = [Jack] external connector

## Fix Approaches (in order of simplicity)

### 1. modprobe model parameter
```bash
echo "options snd-hda-intel model=<MODEL>" | sudo tee /etc/modprobe.d/alsa-fix.conf
sudo reboot
```

Common ALC274 models to try: `auto`, `alc274-eapd`, `alc274-dmic`, `alc274-sense-combo`
For other Realtek codecs: check kernel docs or try `auto` first.

### 2. hdajackretask (GUI tool)
```bash
sudo apt install linux-sound-base alsa-tools-gui
sudo hdajackretask
```
Select codec → find pin → set Override → "Install boot override" → reboot.

### 3. hda-verb (manual pin config, advanced)
```bash
sudo apt install hda-verb
hda-verb /dev/snd/hwC<D>D0 <NID> <Verb> <Parameter>
```

## Pitfalls

### hdajackretask may not show all pins
The tool only exposes pins with specific ALSA mixer controls. Pins marked `[N/A]` in codec info often do NOT appear in hdajackretask's pin list. Don't assume the pin "doesn't exist" — it may just be invisible to the GUI.

**Workaround:** If hdajackretask doesn't show the pin you need, use modprobe model parameter approach instead.

### Model parameter must match codec
`model=alc274-dmic` only works for ALC274. Other codecs have different model names. Check `/sound/pci/hda/patch_realtek.c` in kernel source for available models per codec.

### Modprobe override is persistent
The fix survives reboots. To undo: `sudo rm /etc/modprobe.d/alsa-fix.conf && sudo reboot`.

### Verification after fix
```bash
# Record 3 seconds and play back
arecord -d 3 -f S16_LE -r 44100 /tmp/test.wav && aplay /tmp/test.wav
```

## Hardware Detection Summary

Use this to identify the codec and card number:
```bash
cat /proc/asound/cards          # card numbers
cat /proc/asound/card<N>/codec#0 | head -5   # codec name
```

### patch= firmware override may silently fail
hdajackretask generates a firmware file (e.g. `/lib/firmware/hda-jack-retask.fw`) and adds a `patch=` line to modprobe.d. However, **the Pin Default in the live codec dump may not change** — it still shows the original value. This means the override is NOT applied at the hardware level, even though the file and modprobe option exist. PipeWire/PulseAudio will not create a capture source.

**Diagnosis:** After setting up the firmware patch, check the live codec:
```bash
cat /proc/asound/card<N>/codec#0 | grep -A5 "Node 0x12"  # or relevant pin
```
If `Pin Default` still shows `0x40000000` or `0x411111f0` instead of the patched value, the firmware override failed.

**Workaround:** Use `model=` parameter instead of `patch=`. The `model=` parameter tells the driver which preset to use and is more reliably applied:
```bash
echo "options snd-hda-intel model=alc274-eapd" | sudo tee /etc/modprobe.d/alsa-fix.conf
sudo reboot
```

## Known Issue: MSI Alpha 17 C7VG (Realtek ALC274)
Internal mic pin (Node 0x12) defaults to `0x40000000` ([N/A] Line Out). Only external mic jack (Pin 0x19, `0x03a19030`) is detected. `pactl list sources` shows only `.monitor`, no mic input source.

**Pin layout (card 2):**
- Node 0x12: Internal Mic — Pin Default `0x40000000` [N/A] ← needs fix
- Node 0x19: External Mic Jack — Pin Default `0x03a19030` [Jack] ← working
- Node 0x17: Speaker — Pin Default `0x90170110` [Fixed] ← working
- Node 0x21: Headphone — Pin Default `0x03214020` [Jack] ← working

**Historical note (2026-09):** `model=alc274-eapd` was once believed to fix this, and an hdajackretask firmware patch used pin value `0x90a00160`. Both approaches were re-tested on kernel 7.0.0 (2026-11) and are ineffective — see below.

**Verified fix (kernel 7.0.0, 2026-11-17): sysfs pin override + reconfig**

Correct pin value: **`0x12 0x90a60130`** ([Fixed] Internal Mic, jack-detect ignored).

Runtime fix (no reboot needed — snd-hda-intel hot-reloads cleanly after `systemctl --user stop pipewire*`):
```bash
echo "0x12 0x90a60130" > /sys/class/sound/hwC2D0/user_pin_configs
echo 1 > /sys/class/sound/hwC2D0/reconfig
# verify: codec dump gains "Internal Mic Boost Volume", dmesg shows "Internal Mic=0x12"
```

Persistence: systemd oneshot service `hda-alc274-intmic.service` (enabled, `Before=user@1000.service`, runs `/usr/local/bin/hda-alc274-intmic.sh`, idempotent). Verification: acoustic loopback (speaker-test 1kHz + parecord) — dead input rms≈36 vs working rms≈1400-5500.

**reconfig runtime hazards (both hit live, script handles all):**
1. `echo 1 > reconfig` returns EBUSY ("Device or resource busy") while ANY process holds the codec — including just the ALSA *control* device (WirePlumber keeps `controlC*` open). Must stop the audio stack first and wait (`fuser -s /dev/snd/controlC<N>`) until clear.
2. Stopping `pipewire.service`/`pipewire-pulse.service` is NOT enough — the `.socket` units instantly re-activate them. Stop `pipewire.socket pipewire-pulse.socket` too.
3. reconfig destroys/recreates the ALSA PCM devices; a running WirePlumber can miss the re-added card and fall back to Dummy Output (`auto_null.monitor` as default source, no `alsa_input` source). After the fix, check for a real capture source and restart the stack if missing.
4. The script runs as root and drives the user session via `runuser -u <user> -- env XDG_RUNTIME_DIR=/run/user/1000 systemctl --user ...` (runuser refuses to run as non-root).

**What does NOT work on this machine/kernel (do not retry):**
1. `model=alc274-eapd` / `alc274-dmic` / `alc274-sense-combo` / `auto` — param loads (check `/sys/module/snd_hda_intel/parameters/model`) but pin 0x12 and dmesg autoconfig are unchanged. Likely no such model names for ALC274 or none touch pin 0x12.
2. `patch=` firmware (`/lib/firmware/hda-jack-retask.fw`): dmesg says "Applying patch firmware" but the [pincfg] override is silently dropped (user_pin_configs stays empty, autoconfig unchanged) — with both the old `0x90a00160` and the correct `0x90a60130` value.

**Side symptom & pitfall — default source stuck on `.monitor`:** when no usable capture route exists, WirePlumber computes the sink's monitor as `default.audio.source` and ignores `wpctl set-default` / `pactl set-default-source` (configured value lands in `~/.local/state/wireplumber/default-nodes` but metadata stays on the sink name). Do not debug this as a PipeWire bug — it self-resolves once the internal mic pin is fixed and a real capture route exists.
