# -*- coding: utf-8 -*-
"""把头上那台头显里当前摆好的商品（目录 + 模型）拷到电脑的 店/ 里。"""
import json
import os
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
SHOP_DIR = os.path.join(BASE, "店")
MODELS = os.path.join(SHOP_DIR, "models")
ADB = r"C:\Users\Administrator\AppData\Local\Android\Sdk\platform-tools\adb.exe"
DEV_FILES = "/sdcard/Android/data/com.itemshop.app/files"


def run(args, capture=True):
    return subprocess.run(
        args, capture_output=capture, text=True, encoding="utf-8", errors="replace"
    )


def main():
    os.makedirs(MODELS, exist_ok=True)
    if not os.path.isfile(ADB):
        print("找不到 adb：%s" % ADB)
        return
    out = run([ADB, "devices"]).stdout or ""
    dev = None
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            dev = parts[0]
            break
    if not dev:
        print("没找到在线设备，先让头显和电脑同一 WiFi、开着无线调试")
        return
    print("设备：%s" % dev)

    cat_dev = DEV_FILES + "/shop/catalog.json"
    r = run([ADB, "-s", dev, "exec-out", "cat", cat_dev])
    if r.returncode != 0 or not (r.stdout or "").strip().startswith(("{", "[")):
        print("读不到头显里的商品目录：%s" % (r.stderr or "").strip())
        return
    text = r.stdout
    open(os.path.join(SHOP_DIR, "catalog.json"), "w", encoding="utf-8").write(text)
    data = json.loads(text)
    items = data if isinstance(data, list) else data.get("items", [])
    print("目录里 %d 件商品" % len(items))
    for it in items:
        p = (it.get("path") or "").strip()
        if not p:
            continue
        name = os.path.basename(p)
        dst = os.path.join(MODELS, name)
        if os.path.isfile(dst) and os.path.getsize(dst) > 1024:
            print("  已有 %s" % name)
            continue
        print("  拷 %s ..." % name)
        r = subprocess.run([ADB, "-s", dev, "pull", p, dst])
        if r.returncode != 0:
            print("    失败：%s" % name)
    print("完成。现在双击 2_开店主模式.bat 就能用电脑开店了。")


if __name__ == "__main__":
    main()
