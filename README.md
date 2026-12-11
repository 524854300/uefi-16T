# uefi-16T — 魅族 16T (m928q, SM8150) 的 UniXNU 引导固件构建仓库

## 这个仓库做什么

UniXNU 的完整启动链：

```
Android ABL → BootShim → Mu-Silicium UEFI (FD) → DarwinBoot → XNU kernel
```

本仓库负责**前半段**（BootShim + UEFI + DarwinBoot），产出可 `fastboot boot` 的 `Mu-16T-unixnu.img`。
XNU 内核与 payload 由姊妹仓库 `UniXNU-16T` 构建（已编译完成，见 `D:\m928q-9008\build-output\`）。

payload 由 DarwinBoot 从 FAT 卷扫描 `\EFI\UniXNU\unixnu.toml` 定位（**不硬编码 `cust` 分区**），
16T 上刷到 `custom` 分区即可。

## 构建策略（重要）

`uefi-sheng` 伞仓库只有 `cepheusPkg` 的完整设备包（AcpiTables、Silicium-ACPI、
QcomPkg 二进制 blob），**没有 16T 设备包**。从零移植一个 EDK2 设备包需补 AcpiTables/
显示 DXE/内存映射，工作量大且无真机 DTB 无法验证。

因此 CI 采用**两段式**：

1. **构建段**：用已验证的 `cepheusPkg` + UniXNU overlay 编出含 DarwinBoot 的固件
   （patch 原样复用 sxl47/uefi-cepheus，零改动，构建链 100% 可靠）。
2. **16T 化段**：`scripts/repack_dtb.py` 把 boot.img kernel 段尾部的 DTB 换成 `dtb/meizu16t.dtb`。
   bootimg 布局：`page=2048 | kernel=gzip(BootShim+FD) || appended-DTB | ramdisk="dummy"`。
   脚本保留 gzip 固件流逐字节不变，只替换 FDT blob 并重算 `kernel_size`，已本地往返验证。

这样产物 = "成熟的 cepheus 固件 + 16T DTB"，风险最低。

## ⚠️ 已知限制（必须看）

**预检性质**：当前 `dtb/meizu16t.dtb` 与 cepheus 参考 DTB **字节相同**——因为我们手上
**没有 16T 真机 DTB**。已核对：

- `dump/dtb/boot-stock.dtb`（54KB）实际是 APQ8016 SBC 的错误 DTB，不是 16T 真机
- `boot-orig.bin` 里的 488KB DTB 全是 SA8155/SM8150 通用模板库（SoC 变体），非 16T 板级

真正的阻塞点：**UEFI GOP 的 framebuffer 来自编译进 FD 的显示 DXE（cepheus 三星 s6e3 面板），
不是来自 DTB/ADT**。所以本固件是"探测用"——目标是先点亮、读真机 `video pa`，
再据此改造。它不是最终可用的 16T 固件。

详细真机探测步骤见 `D:\m928q-9008\preflight-kit\真机探测步骤.md`。

## 产物

CI 每次构建发布到 Releases（tag `uefi16t-<run_id>`）：

| 文件 | 说明 |
|---|---|
| `Mu-16T-unixnu.img` | 16T DTB + UniXNU/DarwinBoot 固件（主产物，预检版）|
| `Mu-16T-unixnu-base.img` | 换 DTB 前的原始 cepheus+UniXNU 固件（对照用）|
| `Mu-16T-stock-16t.img` | 无 UniXNU 组件的 stock 对照（诊断用）|

## 目录

- `.github/workflows/build-uefi.yml` — 云端构建（ubuntu-24.04，150min，自动发 release）
- `overlay/unixnu-fv.patch` — 注入 UniXNU 菜单 + UniXNUDxe + DarwinBoot（5 处，原样复用）
- `overlay/darwinboot-diag.patch` — 交接日志绿条移到底部，重复打印 `video pa`/`entry pa`
- `device/meizu16tPkg/` — 16T EDK2 设备包草案（屏 1080×2232、SMBIOS 型号；**当前 CI 未使用**，保留为后续完整移植的底稿）
- `configs/meizu16t.toml` — FD 布局（base 0x9FC00000/size 0x300000，待真机核对）
- `dtb/meizu16t.dtb` — 当前预检 DTB（= cepheus 参考，待真机 DTB 替换）
- `scripts/repack_dtb.py` / `verify_dtb.py` — bootimg DTB 替换与校验（已验证）

## 依赖关系

- `UniXNU/uefi-sheng` @ `0eb4514` — Mu-Silicium 分支，含 cepheusPkg
- `UniXNU/UniXNU` (main) — UniXNU 伞仓库，提供 UniXNUPkg + DarwinBoot 源码
- 二者均为公开仓库，CI 云端 clone，本机无需 Linux/EDK2 环境

## 下一步（拿到真机 DTB 后）

1. 把真机 DTB 替换到 `dtb/meizu16t.dtb`，重跑 CI
2. 若真机 `video pa != 0x9c000000`，改 `device/meizu16tPkg/Library/MemoryMapLib/MemoryMapLib.c` 的 Display Reserved 和 `configs/meizu16t.toml`，并启用 meizu16tPkg 完整构建
3. 更新 `UniXNU-16T` 仓库 ADT 的 framebuffer 地址，重编 payload
