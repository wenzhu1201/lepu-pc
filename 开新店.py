# -*- coding: utf-8 -*-
"""把自己的机器变成一间干净的新店：清空商品目录、把上一位店主的模型移到备份夹、重设店名。
程序、后台、公网隧道都不用重装。"""
import json
import os
import shutil
import time

BASE = os.path.dirname(os.path.abspath(__file__))
SHOP_DIR = os.path.join(BASE, "店")
MODELS = os.path.join(SHOP_DIR, "models")
CATALOG = os.path.join(SHOP_DIR, "catalog.json")
LINKS = os.path.join(SHOP_DIR, "shop.json")
NAME_FILE = os.path.join(SHOP_DIR, "店名.txt")


def main():
    os.makedirs(MODELS, exist_ok=True)
    items = []
    if os.path.isfile(CATALOG):
        try:
            items = json.loads(open(CATALOG, encoding="utf-8").read())
        except Exception:
            items = []
    mods = [f for f in os.listdir(MODELS) if os.path.isfile(os.path.join(MODELS, f))]

    print("当前店里有 %d 件商品、%d 个模型文件。" % (len(items), len(mods)))
    print("开新店 = 商品清空（模型先备份到 _前任商品备份_日期\\，不删）。")
    ans = input("确定要开一间我自己的新店吗？输入 y 回车：").strip().lower()
    if ans != "y":
        print("已取消，什么都没动。")
        return

    stamp = time.strftime("%Y%m%d_%H%M")
    bak = os.path.join(SHOP_DIR, "_前任商品备份_" + stamp)
    os.makedirs(bak, exist_ok=True)
    if os.path.isfile(CATALOG):
        shutil.copy2(CATALOG, os.path.join(bak, "catalog.json"))
    if os.path.isfile(LINKS):
        shutil.copy2(LINKS, os.path.join(bak, "shop.json"))
    moved = 0
    for f in mods:
        src = os.path.join(MODELS, f)
        shutil.move(src, os.path.join(bak, f))
        moved += 1

    open(CATALOG, "w", encoding="utf-8").write(
        json.dumps([], ensure_ascii=False, indent=1)
    )
    open(LINKS, "w", encoding="utf-8").write(
        json.dumps({"name": "", "xianyu": "", "bili": ""}, ensure_ascii=False, indent=1)
    )
    nm = input("给新店起个名（直接回车就叫“我的小店”）：").strip()
    os.makedirs(SHOP_DIR, exist_ok=True)
    open(NAME_FILE, "w", encoding="utf-8").write(nm or "我的小店")

    print("")
    print("已开张：商品 0 件，店名「%s」。" % (nm or "我的小店"))
    print("上一位店主的 %d 个模型搬到：%s" % (moved, bak))
    print("接下来：双击 2_开店主模式.bat，浏览器开 http://127.0.0.1:8765/admin 上架你自己的商品。")


if __name__ == "__main__":
    main()
