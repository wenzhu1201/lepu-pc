# -*- coding: utf-8 -*-
"""把电脑上 店/ 里的商品（目录 + 模型）推回头显，让头显里的店也跟电脑一致。"""
import json
import os
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
SHOP_DIR = os.path.join(BASE, "店")
MODELS = os.path.join(SHOP_DIR, "models")
CATALOG = os.path.join(SHOP_DIR, "catalog.json")
ADB = r"C:\Users\Administrator\AppData\Local\Android\Sdk\platform-tools\adb.exe"
DEV_FILES = "/sdcard/Android/data/com.itemshop.app/files"


def dev():
    out = subprocess.run([ADB, "devices"], capture_output=True, text=True).stdout or ""
    for line in out.splitlines()[1:]:
        p = line.split()
        if len(p) >= 2 and p[1] == "device":
            return p[0]
    return None


def main():
    if not os.path.isfile(ADB):
        print("找不到 adb：%s" % ADB)
        return
    d = dev()
    if not d:
        print("没找到在线设备：先让头显和电脑同一 WiFi、开着无线调试")
        return
    if not os.path.isfile(CATALOG):
        print("电脑上还没有 catalog.json")
        return
    print("设备：%s" % d)
    subprocess.run([ADB, "-s", d, "shell", "mkdir", "-p", DEV_FILES + "/shop"])
    r = subprocess.run([ADB, "-s", d, "push", CATALOG, DEV_FILES + "/shop/catalog.json"])
    print("目录 %s" % ("已推送" if r.returncode == 0 else "推送失败"))
    if os.path.isdir(MODELS):
        for name in sorted(os.listdir(MODELS)):
            src = os.path.join(MODELS, name)
            if not os.path.isfile(src):
                continue
            print("  推模型 %s ..." % name)
            subprocess.run([ADB, "-s", d, "push", src, DEV_FILES + "/shop/" + name])
    # 让头显里的应用重启一次，读新目录
    subprocess.run([ADB, "-s", d, "shell", "am", "force-stop", "com.itemshop.app"])
    subprocess.run([ADB, "-s", d, "shell", "am", "start", "-n",
                    "com.itemshop.app/.platform.LaunchActivity"])
    print("完成。头显里的应用已重启，商品和电脑一致了。")


if __name__ == "__main__":
    main()
