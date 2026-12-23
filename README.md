# UniXNU fuxi — 8+128 GB dual-boot fork

Part of [UniXNU](https://github.com/UniXNU/UniXNU). Xiaomi 13 (`fuxi`, SM8550), built on [UniXNU-sm8550-common](https://github.com/UniXNU/UniXNU-sm8550-common) and [uefi-fuxi](https://github.com/UniXNU/uefi-fuxi).

Target: **iOS 27.0.1 (`24A446`, V57AP)** — 16 KiB CPU / 4 KiB GPU hybrid, `NativeMetal`, locked 120 Hz DPU 9.0 UBWC 4.0 scanout, pure-kernel audio/haptics/camera/sensors/baseband, and `AppleAuthStore`.

## This fork: 8 GB RAM + 128 GB dual-boot

Xiaomi 13 8+128 GB (`fuxi`), preserving HyperOS 4 in Android:

- **Partition layout:** the last 32 GiB of `userdata` was carved into a new GPT partition `unixnu`
  (`/dev/block/sda33`, LBA `22221568..30610175`, 4096-byte LBAs). Android `userdata` (`sda32`) is
  72.9 GiB (LBA `3110976..22221567`) and remains the default boot.
- **Root image target:** `board.toml [userdata]` uses the `unixnu` LBA range; the packaging workflow patches
  `drivers/ShengUfs/RootLayout.h` `wanted[] = "userdata"` to `"unixnu"`. The userdata image includes the
  header-only `CONFIG_XNU_SOURCE_STORAGE_TABLES="userdata"` policy tables as `OS.vroot` / `SystemOS.vroot`
  objects (`scripts/prepare-fuxi-root-policies.py --build-tables` + `unixnu build userdata --object ...`).
- **8 GB RAM map:** 4.875 GiB contiguous high-DRAM window (`dts/fuxi.dts` `0x8c0004000..0x9f8004000`,
  `owned_memory_size = 0x138000000`) fits below the dynamic UEFI map's 96 MiB top guard (`0x9fa000000`),
  with `owned_memory_excluded_ranges = 64` (ABL FDT hole inside the high DRAM run) and outside memory
  `0x880004000..0x8bb300000` (`owned_memory_outside_ranges = 64`, `owned_memory_outside_reserved = ["0x880000000:0x4000"]`).
- **Data:** 14 GiB persistent APFS Data (`data_gib = 14`) with `skip_setup = true`; root image 15.49 GiB +
  14 GiB Data + 1 GiB log reserve + 4 MiB guard fits 32 GiB with 1.5 GiB headroom.
- **Boot:** iOS always boots **RAM-only** via `fastboot boot boot-8gb.img`; `boot_a` is never flashed and every
  normal reboot returns to HyperOS. Flash only `fastboot flash unixnu out/userdata-root-sparse-unixnu-32g.img`.

## Build & Boot (upstream workflow)

1. Run `.github/workflows/package.yml`:
   - `use_github_hosted=true`, `macos_label=macos-26` (arm64; Intel runners have no Homebrew x86_64 bottles)
   - `ram=8gb`, `init_data=true`, `data_size_gib=14`, `unique_chip_id=<8 hex>`, `root_image=true` (root image can
     also be built locally on Linux with `ipsw` AEA decryption + `prepare-fuxi-root-policies.py --build-tables` +
     `unixnu build userdata --object OS.vroot=... --object SystemOS.vroot=...`).
2. First install (dual-boot `unixnu` partition only):
   ```sh
   fastboot flash unixnu userdata-root-sparse.img
   fastboot reboot                      # Android must boot normally
   ```
3. Boot iOS from RAM (does not touch any partition):
   ```sh
   fastboot boot boot-8gb.img
   ```
   A failed iOS boot test only needs a force reboot (power key) to return to Android.

Subsystem status and hardware verification records are maintained in [porting.toml](porting.toml).
