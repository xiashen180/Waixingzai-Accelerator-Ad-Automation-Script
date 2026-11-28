#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""外星仔加速器 · 模拟器端环境自检。

把「能不能跑」拆成一条条可验证的事实，别等跑到第 40 秒才报错：

    1. Python / venv 依赖（uiautomator2）
    2. config.json 有没有填全、路径在不在
    3. MuMu 主程序、实例状态、adb 端口
    4. adb 能不能连上、是不是 root
    5. 外星仔 App 装没装、版本号
    6. OAID 注入链路（ksud / 品牌属性 / persist.oaid）
    7. 屏幕方向（竖屏才点得到按钮）
    8. 凭据：output/device.txt（dvc）、output/cred.json

用法：
    .venv\\Scripts\\python.exe src\\tools\\doctor.py            # 完整自检
    .venv\\Scripts\\python.exe src\\tools\\doctor.py --no-device # 只看配置和文件，不连模拟器

退出码：0 全部通过（允许 WARN），1 有 FAIL。
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from etalien import OUT_DIR, ROOT                 # noqa: E402
from etalien import config as cfg                 # noqa: E402
from etalien.procs import capture                 # noqa: E402

OK, WARN, FAIL = "OK", "WARN", "FAIL"
_rows = []


def _row(step, name, status, detail="", hint=""):
    _rows.append((step, name, status, detail, hint))
    print("[%-4s] %-22s %s%s" % (status, name, ("  " + detail) if detail else "",
                                 ("\n         -> " + hint) if hint and status != OK else ""))


def check_python():
    v = "%d.%d.%d" % sys.version_info[:3]
    try:
        import uiautomator2  # noqa: F401
    except Exception as e:
        _row(1, "Python / 依赖", FAIL, "Python %s" % v,
             "缺 uiautomator2：%s\n            用 .venv\\Scripts\\python.exe 跑，"
             "或 pip install -r requirements.txt" % e)
        return False
    _row(1, "Python / 依赖", OK, "Python %s + uiautomator2" % v)
    return True


def check_config():
    path = cfg.CONFIG_FILE
    if not os.path.exists(path):
        _row(2, "config.json", FAIL, "不存在",
             "复制 config.example.json 为 config.json 再填")
        return False
    try:
        with open(path, encoding="utf-8") as f:
            json.load(f)
    except Exception as e:
        _row(2, "config.json", FAIL, "JSON 解析失败：%s" % e, "检查逗号/引号")
        return False

    missing = []
    for key, fn in (("mumu_manager", cfg.mumu_manager), ("adb_path", cfg.adb_path),
                    ("serial", cfg.serial), ("mumu_vmindex", cfg.vmindex),
                    ("oaid", cfg.oaid)):
        try:
            fn()
        except SystemExit:
            missing.append(key)
    if missing:
        _row(2, "config.json", FAIL, "缺字段：%s" % ", ".join(missing),
             "按 config.example.json 补齐")
        return False

    bad = [k for k, v in (("mumu_manager", cfg.mumu_manager()),
                          ("adb_path", cfg.adb_path())) if not os.path.exists(v)]
    if bad:
        _row(2, "config.json", FAIL, "路径不存在：%s" % ", ".join(
            "%s=%s" % (k, getattr(cfg, k)()) for k in bad),
            "MuMu 装到别处了？改 config.json 里这两项")
        return False
    _row(2, "config.json", OK, "必填项齐全，路径存在")
    return True


def check_mumu(no_device=False):
    mgr = cfg.mumu_manager()
    if no_device:
        _row(3, "MuMu 实例", WARN, "跳过（--no-device）")
        return False
    rc, out, err = capture([mgr, "info", "-v", cfg.vmindex()], timeout=30)
    if rc != 0 or not out.strip():
        _row(3, "MuMu 实例", FAIL, "MuMuManager info 失败 rc=%s" % rc,
             "确认 %s 能直接跑（首次会弹 UAC）" % mgr)
        return False
    try:
        info = json.loads(out)
    except Exception:
        info = {}
    started = bool(info.get("is_android_started"))
    proc = bool(info.get("is_process_started"))
    detail = "实例 %s：%s / 进程 %s / Android %s" % (
        cfg.vmindex(), "已启动" if started else "未启动",
        "在跑" if proc else "没跑", info.get("android_version", "?"))
    if started:
        _row(3, "MuMu 实例", OK, detail)
        return True
    _row(3, "MuMu 实例", WARN, detail,
         "先手动开一次模拟器（或直接跑 adwatch，它会自己拉起来）")
    return False


def check_adb():
    serial = cfg.serial()
    adb = cfg.adb_path()
    rc, out, _ = capture([adb, "connect", serial], timeout=25)
    rc, out, _ = capture([adb, "devices"], timeout=25)
    line = [l for l in out.splitlines() if serial in l]
    state = line[0].split("\t")[-1].strip() if line else ""
    if state != "device":
        _row(4, "adb 连接", FAIL, "%s -> %r" % (serial, state or "不在列表里"),
             "模拟器起了吗？端口不对就改 config.json 的 serial"
             "（MuMu 新版 16384，老版 7555）")
        return False
    _row(4, "adb 连接", OK, "%s  device" % serial)
    return True


def _sh(adb, serial, cmd, timeout=25):
    rc, out, err = capture([adb, "-s", serial, "shell", cmd], timeout=timeout)
    return (out or err).strip()


def check_device():
    """设备侧：root、包、OAID 链路、屏幕方向、设备 ID。"""
    adb, serial = cfg.adb_path(), cfg.serial()
    ok_any = True

    who = _sh(adb, serial, "id")
    is_root = who.startswith("uid=0")
    if is_root:
        _row(5, "adb root", OK, who[:40])
    else:
        _row(5, "adb root", WARN, who[:40],
             "非 root 读不到 SharedPreferences、也刷不了品牌属性。"
             "跑一次 adb root（adwatch 会自动做）")
        ok_any = False

    pkg = _sh(adb, serial, "pm path com.etalien.booster")
    if "package:" in pkg:
        ver = _sh(adb, serial, "dumpsys package com.etalien.booster | grep versionName")
        ver = ver.split("=")[-1].strip() if "=" in ver else "?"
        _row(6, "外星仔 App", OK, "已装 v%s" % ver)
    else:
        _row(6, "外星仔 App", FAIL, "没装 com.etalien.booster",
             "把 APK 拖进模拟器装好并登录（同一账号）")
        ok_any = False

    # /data/adb 只有 root 读得到 —— 非 root 时「读不到」不能当成「没装」。
    cand = ["/data/adb/ksud", "/data/adb/ksu/bin/resetprop", "/data/adb/magisk/resetprop"]

    def exists(path):
        out = _sh(adb, serial, "ls -d %s 2>/dev/null" % path)
        return out.strip().splitlines()[-1].strip() == path if out.strip() else False

    resetprop_ok = False
    if not is_root:
        _row(7, "resetprop (root)", WARN, "当前非 root，无法确认",
             "先 adb root（adwatch 会自动做），再回来看这一项")
    else:
        found = [p for p in cand if exists(p)]
        resetprop_ok = bool(found)
        if found:
            _row(7, "resetprop (root)", OK, found[0])
        else:
            _row(7, "resetprop (root)", WARN, "都没找到：%s" % ", ".join(cand),
                 "改 ro.product.* 要靠 KernelSU/Magisk 的 resetprop；"
                 "没有的话广告大概率无填充（品牌属性刷不进去）")

    brand = _sh(adb, serial, "getprop ro.product.manufacturer")
    oaid = _sh(adb, serial, "getprop persist.oaid")
    want = cfg.oaid()
    good = brand.strip().lower() == "oneplus" and want and want in (oaid or "")
    _row(8, "OAID 环境", OK if good else WARN,
         "brand=%r oaid=%r" % (brand, (oaid or "")[:12]),
         "不满足时跑一次 adwatch（它的 ensure_ready 会自动注入），"
         "或按 README 手动注入" + ("" if resetprop_ok or not is_root else "；注意 resetprop 缺失"))

    size = _sh(adb, serial, "wm size")
    wm = size.replace("Physical size:", "").strip()
    try:
        w, h = [int(x) for x in wm.split(":")[-1].strip().split("x")]
    except Exception:
        w = h = 0
    if w and h and w < h:
        _row(9, "屏幕方向", OK, "%dx%d 竖屏" % (w, h))
    elif w and h:
        _row(9, "屏幕方向", WARN, "%dx%d 横屏" % (w, h),
             '改成竖屏：MuMuManager.exe setting -v %s -k resolution_mode -val phone.1'
             % cfg.vmindex())
    else:
        _row(9, "屏幕方向", WARN, "读不到 wm size")

    dvc = os.path.join(OUT_DIR, "device.txt")
    if os.path.exists(dvc) and open(dvc, encoding="utf-8").read().strip():
        _row(10, "设备 ID (dvc)", OK, "output/device.txt 已就绪")
    else:
        _row(10, "设备 ID (dvc)", WARN, "output/device.txt 不存在",
             "接口会校验它属于当前账号，两条路：\n             "
             "① 从 PC 客户端的本机指纹算（不用管理员，推荐）：\n                 "
             ".venv\\Scripts\\python.exe src\\tools\\etapi.py dvc\n             "
             "② 开 PC 客户端并登录后提权抓内存：etapi.py scan")

    if os.path.exists(os.path.join(OUT_DIR, "cred.json")):
        _row(11, "凭据 cred.json", OK, "已存在（adwatch 每轮会复写 android-app 那份）")
    else:
        _row(11, "凭据 cred.json", WARN, "还没有凭据",
             "跑一次 adwatch 会自动从 App 里读；也可以 etapi.py scan 抓 PC 端的")
    return ok_any


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-device", action="store_true", help="只查配置和文件，不连模拟器")
    a = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    print("外星仔加速器 · 模拟器端自检")
    print("项目根目录: %s" % ROOT)
    print("-" * 72)

    check_python()
    if not check_config():
        print("-" * 72)
        print("配置没通过，后面的检查跳过。")
        return 1
    if not a.no_device:
        if check_mumu():
            if check_adb():
                check_device()
    else:
        check_mumu(no_device=True)

    fails = [r for r in _rows if r[2] == FAIL]
    warns = [r for r in _rows if r[2] == WARN]
    print("-" * 72)
    print("通过 %d 项，警告 %d 项，失败 %d 项" %
          (len([r for r in _rows if r[2] == OK]), len(warns), len(fails)))
    if fails:
        print("先把 FAIL 解决掉再跑 adwatch。")
    elif warns:
        print("WARN 不影响启动，但可能让广告无填充 —— 建议按提示收一下。")
    else:
        print("环境齐了，可以跑：.venv\\Scripts\\python.exe src\\scripts\\adwatch.py --dry-run")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
