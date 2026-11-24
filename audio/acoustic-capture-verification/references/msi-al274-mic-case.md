# MSI Alpha 17 C7VG (ALC274) — mic investigation state (2026-11-18)

Ongoing case: internal mic does not pick up acoustics on ANY tested config. Kept here so
the next session doesn't redo the matrix.

## Hardware map (card 2, HDA codec ALC274 on 05:00.6)

- ADC 0x07 (the only capture ADC) ← selector 0x24 ← {0x12, 0x13, 0x18}
- Node 0x12/0x13: Pincap IN-only, **no VRef** → digital-mic-style pins (or floating analog)
- Node 0x18: Pincap IN + Detect
- Node 0x19: external mic jack (works electrically; floating when unplugged = white noise ~rms 125)
- ACP (05:00.5, PCI 1022:15e2 rev 0x62): only `snd_rpl_pci_acp6x` binds (power on/off stub —
  NO platform device, NO machine driver, NO card). `snd_acp_pci` probe = ENODEV.
  Machine driver `snd-amd-acpi-mach` needs `acp-audio-device-type` ACPI property on the ACP
  companion to create a DMIC card — DSDT has `_WOV` (returns One) but NO `acp-audio-device-type`.
  DSDT EC field has `MICL` (mic lock bit?) at EC+0x2C — unexplored lead.

## Matrix results (2026-11-18, mixer-reset bug FIXED first)

All combos DEAD (real white noise rms ~390-480, comb 1.0-1.1x, flatness 0.91-0.96):
pins {0x12, 0x13} × models {none, alc269-dmic, alc271-dmic, inv-dmic, alc269vb-dmic, alc283-int-mic}.
Dual-pin (0x12+0x13) + alc269-dmic + GPIO all-on → also dead.

## Traps that produced FALSE results (do not repeat)

1. **reconfig resets capture mixer** (`Capture Switch=off`, `Volume=0`) → arecord reads all-zero.
   All-zero = rig bug, NOT dead mic. Fix: after every reconfig set
   `amixer cset name='Capture Switch' on`, `name='Capture Volume' 63`, `name='Internal Mic Boost Volume' 3`.
2. **hda_intel `model=` is a per-card array**: `model=alc269-dmic` applies to chip #0 (NVIDIA HDMI).
   Card 2 needs `model=,,alc269-dmic`.
3. **RMS loopback verification is crosstalk** — speaker output couples electrically into any pin.
   Use reverb-tail discrimination or silent fan-comb analysis instead.

## Verdict (updated 2026-11-18 late)

Codec-side DMIC config alone is insufficient — full pin×model matrix is dead. Strongest
remaining hypothesis: the mic array is a PDM mic on the AMD ACP (05:00.5), gated somewhere.

### ACP-side kernel facts (read from linux-source-7.0.0, sound/soc/amd/*)
- rev 0x62: only `snd_rpl_pci_acp6x` matches (its revision switch case 0x62) — a power
  on/off stub ONLY: no platform devices, no machine driver, no card.
- `snd_pci_ps` (ps/pci-ps.c — creates the `acp-ps-pdm-dmic` DMIC capture) accepts only
  revisions 0x63/0x70/0x71/0x72 → rejects 0x62 at probe ("acp63/acp70/acp71 pci device not found").
- `snd_acp_pci` + `snd_amd_acpi_mach` machine driver path: `get_acp63_device_config`/
  `check_acp_config` require an ACPI CHILD of the ACP companion with property
  `acp-audio-device-type` = 2 (ACP_DMIC_DEV) at _ADR 2, AND `_WOV` returning nonzero.
  Our DSDT has `_WOV` → One (firmware declares a voice device!) but NO
  `acp-audio-device-type` property → probe logs "No PDM or SoundWire manager devices found".
- So a capture card needs EITHER a kernel patch (widen the revision switch to 0x62 and/or
  force is_pdm_dev) OR an ACPI SSDT override injecting `acp-audio-device-type`.

### ACPI evidence the mic is ACP-side
- `\_SB.PCI0.GP17.ACP` has `_WOV` (Wake-on-Voice) returning One. SSDT19 also Notify()s the
  ACP device (0x02 = Device Wake).
- EC RAM (DSDT OperationRegion, SystemMemory 0xFE0B0400): field `MICL` at +0x2C bit 1 —
  possible mic-lock/mute gate (unverified; /dev/mem reads blocked by lockdown).

### External fixes verified for this exact model (MSI Alpha 17 C7VG)
- MSI official forum, SOLVED thread 396300: the Windows mic-array outage on this model was
  fixed by an **EC reset** ("perform EC reset to let the device reconnect… more like the
  hardware issue"). Procedure: shutdown, unplug AC, hold power button ~30 s, boot.
- Manjaro forum (MSI Alpha 15, same family): fix = **BIOS settings reset** (user had toggled
  an engineering-menu option). Both fixes point at EC/BIOS-level gating of the mic array.

### Module-signing gate (kernel-patch route)
- SecureBoot on; unsigned modules rejected. `/var/lib/shim-signed/mok/MOK.priv` exists (0600
  root — sign-file must run as root) but signing with it still yields "Key was rejected by
  service": the MOK is NOT enrolled (`mokutil --list-enrolled` shows only the Canonical CA).
  Enrolling = `mokutil --import /var/lib/shim-signed/mok/MOK.der` + reboot + physical
  confirmation in the MOK manager.
- Practical order: EC reset + BIOS reset FIRST (zero software risk); kernel patch + MOK
  enrollment only if those fail.

### Process note — long silent loop discipline
The overnight autonomous matrix correctly concluded DEAD everywhere but kept grinding more
variants instead of escalating; the user's morning reaction ("还没找到解决办法吗") shows the
failure mode. When a silent test loop reaches its exhaustion point, STOP and deliver a status
report naming the single physical step the user must do (EC/BIOS reset, reboot, …).
