# AMD iGPU DMCUB / PSR Freeze (hybrid laptop + external monitor)

Symptom: built-in panel freezes (mouse/keyboard alive, external monitors keep working), often a few times per day. Users may blame the NVIDIA driver because "GPU = NVIDIA" — verify attribution first.

## Log signature (all three appear together)

```
amdgpu 0000:XX:00.0: [drm] *ERROR* dc_dmub_srv_log_diagnostic_data: DMCUB error - collecting diagnostic data
amdgpu 0000:XX:00.0: [drm] *ERROR* [CRTC:XX:crtc-0] flip_done timed out
kwin_wayland_drm: Pageflip timed out! This is a bug in the amdgpu kernel driver   # spams ~1/s, ongoing
```

Known upstream: Launchpad #2162904 ("amdgpu panel self-refresh on dual-gpu laptops"), Framework knowledgebase (same three signatures on Ryzen 7040/AI 300).

## Root cause

PSR (Panel Self Refresh) state transition on the eDP panel hangs DMCUB (display microcontroller). Triggered especially when an external display is connected on the dGPU and the panel idles/sleeps-wakes. The frozen output is the amdgpu-driven panel — NOT the NVIDIA side.

## Attribution check (rule out NVIDIA first)

```bash
nvidia-smi                                  # healthy driver = NVIDIA exonerated
modinfo nvidia | grep signer                # Canonical signer = fine
dkms status; ls /lib/modules/$(uname -r)/updates/dkms/   # empty = no SB/DKMS shadow
grep -iE "amdgpu.*ERROR|Pageflip" <(sudo dmesg) | tail    # the real fault line
```

## Fix (validated on MSI Alpha 17 C7VG, Radeon iGPU + RTX 4070)

Kernel boot param `amdgpu.dcdebugmask=0x410` = DC_DISABLE_PSR (0x10) | DC_DISABLE_REPLAY (0x400):

```bash
# /etc/default/grub
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash amdgpu.dcdebugmask=0x410"
sudo update-grub
sudo reboot
# verify after reboot:
cat /sys/module/amdgpu/parameters/dcdebugmask   # expect 1040
```

Escalation ladder if flicker persists: `0x210` (PSR + PSR-SU), then `0x12` (+ disable stutter), then `KWIN_DRM_NO_DIRECT_SCANOUT=1` in `/etc/environment`. Dial back to `0x10` if battery life matters (PSR saves idle power; trade-off is minor).

## Pitfalls

- **Runtime debugfs toggle is NOT a no-reboot workaround under SecureBoot.** `echo 1 > /sys/kernel/debug/dri/*/eDP-1/disallow_edp_enter_psr` returns EPERM even as root when kernel lockdown is active. Boot param is the only channel.
- **Module params apply at load time** — reboot is mandatory.
- **A DMCUB hang in progress rarely recovers without reboot** — don't waste cycles on compositor restarts before recommending one.
- **dcdebugmask bit meanings** (from amd_shared.h): 0x1 STUTTER... see kernel docs; PSR=0x10, PSR_SU=0x200, REPLAY=0x400. Don't confuse 0x8 (CLOCK_GATING) with PSR.
