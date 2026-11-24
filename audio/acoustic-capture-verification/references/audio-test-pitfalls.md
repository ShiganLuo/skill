# Audio capture testing pitfalls & escape hatches

Hard-won traps from silent mic-verdict work (2026-11, MSI ALC274 + AMD ACP session). Each
item cost a wasted matrix pass or a false verdict.

## Rig bugs that masquerade as hardware death

1. **`hda-verb` reconfig resets the capture mixer.** After writing `1 > .../reconfig`, ALSA
   recreates controls: `Capture Switch` → off, `Capture Volume` → 0. arecord then returns
   all-zero frames — looks exactly like a dead mic. Always re-apply
   `amixer cset name='Capture Switch' on; amixer cset name='Capture Volume' 63` after every
   reconfig, and have the analyzer report `CAP_FAIL` (not `DEAD`) on all-zero captures.
2. **`modprobe snd_hda_intel model=X` is a PER-CARD array.** `model=alc269-dmic` applies to
   card 0 (usually HDMI/DisplayPort audio), NOT the codec under test. For card 2 use
   `model=,,alc269-dmic` (empty slots for cards 0,1). An entire 14-combo matrix can silently
   test nothing because the fixup never loaded on the target card.
3. **Detector must prove it can fire.** Calibrate with a known-dead sample (unplugged jack)
   AND a synthetic-alive injection (fan-comb + ambient envelope added to the dead sample).
   If the detector doesn't verdict ALIVE on the synthetic, it can't be trusted to verdict
   DEAD on real captures.

## When every codec pin is dead: check the companion audio processor

On AMD laptops the mic array may be a PDM mic on the AMD ACP (PCI `05:00.5`-class Audio
Coprocesor), not on the HDA codec at all. Diagnosis via kernel source + ACPI (no sound needed):

1. `lspci -v -s <ACP>` → note the **PCI revision** (e.g. rev 0x62 on Dragon Range).
2. Extract the kernel source (`sound/soc/amd/*`, `sound/hda/codecs/realtek/*`) and read the
   driver `probe`'s `switch (pci->revision)` — find which module *claims* your revision and
   what it creates (a real capture card vs a power-management stub with no platform devices).
   Also check the machine-driver DMI quirk table (`acp_quirk_table`) and the
   `acp-audio-device-type` / `acp-audio-config-flag` ACPI property gating.
3. Disassemble ACPI (`acpidump` + `iasl -d`): a `_WOV` (Wake-on-Voice) method on the ACP
   device that returns 1 is firmware's declaration that a voice mic is attached there. EC
   fields like `MICL` may lock the mic (unverified on MSI).
4. `arecord -l` + `modinfo <candidate-module>` corroboration: if only the stub binds and the
   full driver rejects the revision → the Linux capture path genuinely doesn't exist for
   that silicon stepping (don't re-run codec pin matrices; nothing codec-side will help).

## Fix-path gate: can you even load a patched module?

Before designing a kernel-module workaround on a SecureBoot machine, test module loading
first: build a hello-world module, sign with `/var/lib/shim-signed/mok/MOK.priv` (needs root;
key is 0600 root:root), `insmod`. If you get `Key was rejected by service`, the MOK is not
enrolled (`mokutil --list-enrolled`) and the whole patch route needs the user at the MOK
enrollment screen — plan accordingly instead of shipping a module that cannot load.

## Verified external fixes (same/sibling models) — for prioritizing user actions

- MSI Alpha 17 C7VG (Windows, MSI forum SOLVED): **EC reset** fixed a vanished mic array
  (shutdown, unplug AC, hold power ~30s). Sibling Alpha 15 (Manjaro): **BIOS settings
  reset** fixed it. Both suggest firmware/EC-level gating over driver config.
