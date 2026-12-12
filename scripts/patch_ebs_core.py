#!/usr/bin/env python3
"""16T-V4: patch mu_basecore CoreExitBootServices with EBS stage probes and
bypass the two EBS notify callbacks (Before/Exit).  V3 proved EBS-CALL prints
but EBS-RETURN never does, i.e. gBS->ExitBootServices() hangs inside one of its
notification callbacks (SecurityLock audit fires there).  We skip both notify
lists and print screen-visible DEBUG_ERROR probes so a residual hang is pinned
to a precise stage.

Anchor-based string replacement (NOT line-number based): robust against the
988-line CRLF file that github actually checks out.  Every anchor must match
exactly once or the script fails loudly.  Newlines are preserved as CRLF.
"""
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else
            "Mu_Basecore/MdeModulePkg/Core/Dxe/DxeMain/DxeMain.c")
raw = path.read_bytes()
nl = "\r\n" if b"\r\n" in raw else "\n"
text = raw.decode("utf-8")
# normalize to \n for anchor matching, restore original newline at the end
text = text.replace("\r\n", "\n")


def sub_once(old, new, label):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"ANCHOR '{label}' matched {n} times (need exactly 1)")
    text = text.replace(old, new, 1)
    print(f"[ok] {label}")


D = 'DEBUG ((DEBUG_ERROR, "{msg}\\n"));'  # template; .format fills msg

# 1) entry probe + skip BeforeEBS notify list (the deadlocking callback chain)
sub_once(
    "  if (!mExitBootServicesCalled) {\n"
    "    CoreNotifySignalList (&gEfiEventBeforeExitBootServicesGuid);\n",
    "  " + D.format(msg="16T-EBS: BEGIN") + "\n"
    "  if (!mExitBootServicesCalled) {\n"
    "    // 16T-V4: skip BeforeEBS callbacks (SecurityLock deadlock)\n"
    "    // CoreNotifySignalList (&gEfiEventBeforeExitBootServicesGuid);\n"
    "    " + D.format(msg="16T-EBS: BEFORE-NOTIFY-SKIPPED") + "\n",
    "entry + skip BeforeEBS")

# 2) timer-off probe
sub_once(
    "  gTimer->SetTimerPeriod (gTimer, 0);\n",
    "  " + D.format(msg="16T-EBS: TIMER-OFF") + "\n"
    "  gTimer->SetTimerPeriod (gTimer, 0);\n",
    "timer-off")

# 3) map-terminate probe
sub_once(
    "  Status = CoreTerminateMemoryMap (MapKey);\n",
    "  " + D.format(msg="16T-EBS: MAP-TERMINATE-BEGIN") + "\n"
    "  Status = CoreTerminateMemoryMap (MapKey);\n",
    "map-terminate")

# 4) map-ok probe
sub_once(
    "  gMemoryMapTerminated = TRUE;\n",
    "  gMemoryMapTerminated = TRUE;\n"
    "  " + D.format(msg="16T-EBS: MAP-OK") + "\n",
    "map-ok")

# 5) skip ExitEBS notify list
sub_once(
    "  CoreNotifySignalList (&gEfiEventExitBootServicesGuid);\n",
    "  // 16T-V4: skip ExitEBS callbacks (SecurityLock deadlock)\n"
    "  // CoreNotifySignalList (&gEfiEventExitBootServicesGuid);\n"
    "  " + D.format(msg="16T-EBS: EXIT-NOTIFY-SKIPPED") + "\n",
    "skip ExitEBS")

# 6) memory-protect callback probes (before + after)
sub_once(
    "  MemoryProtectionExitBootServicesCallback ();\n",
    "  " + D.format(msg="16T-EBS: MEMPROTECT-CB") + "\n"
    "  MemoryProtectionExitBootServicesCallback ();\n"
    "  " + D.format(msg="16T-EBS: AFTER-MEMPROTECT") + "\n",
    "memprotect")

out = text.replace("\n", nl) if nl == "\r\n" else text
path.write_bytes(out.encode("utf-8"))
print(f"[done] patched {path} ({len(text.split(chr(10)))} lines, nl={nl!r})")
