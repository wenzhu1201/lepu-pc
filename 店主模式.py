# -*- coding: utf-8 -*-
"""
电脑版“店主模式”：
  用电脑当服务器开店，头显里的人随时进来逛，店主不用戴头显。
  - 网页后台  http://127.0.0.1:8765/admin   改店名、加商品（可传 glb/obj/fbx/ply/spz…）、改价、删除
  - HTTP     8765  把 店/catalog.json 和 店/models/ 发给访客
  - UDP      8766  回答头显的“发现小店”广播
  - UDP      8767  语音中转，把一个人的声音转发给房间里其他所有人
只依赖 Python 标准库。
"""
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
SHOP_DIR = os.path.join(BASE, "店")
CATALOG = os.path.join(SHOP_DIR, "catalog.json")
MODELS = os.path.join(SHOP_DIR, "models")
NAME_FILE = os.path.join(SHOP_DIR, "店名.txt")
WEB_DIR = os.path.join(BASE, "web")

HTTP_PORT = 8765
UDP_PORT = 8766
VOICE_PORT = 8767
MAGIC = "ITEMSHP1"
TOKEN = b"SHOPVOICE"
# 头显里商品模型的落地目录（推回头显时就放这里）
DEV_SHOP = "/sdcard/Android/data/com.itemshop.app/files/shop/"
LOCK = threading.Lock()


def shop_name() -> str:
    if os.path.isfile(NAME_FILE):
        try:
            n = open(NAME_FILE, encoding="utf-8-sig").read().strip()
            if n:
                return n
        except Exception:
            pass
    return "文竹的虚拟小铺"


def read_catalog() -> list:
    if not os.path.isfile(CATALOG):
        return []
    try:
        d = json.loads(open(CATALOG, encoding="utf-8").read())
        return d if isinstance(d, list) else d.get("items", [])
    except Exception:
        return []


def write_catalog(items: list):
    with LOCK:
        open(CATALOG, "w", encoding="utf-8").write(
            json.dumps(items, ensure_ascii=False, indent=1)
        )


LINKS = os.path.join(SHOP_DIR, "shop.json")


def shop_links() -> dict:
    d = {"name": shop_name(), "xianyu": "", "bili": ""}
    if os.path.isfile(LINKS):
        try:
            o = json.loads(open(LINKS, encoding="utf-8").read())
            d["xianyu"] = o.get("xianyu", "") or ""
            d["bili"] = o.get("bili", "") or ""
            d["name"] = shop_name()
        except Exception:
            pass
    return d


def write_links(xy: str, bl: str):
    os.makedirs(SHOP_DIR, exist_ok=True)
    open(LINKS, "w", encoding="utf-8").write(
        json.dumps({"name": shop_name(), "xianyu": xy, "bili": bl}, ensure_ascii=False, indent=1)
    )

ADMIN_HTML = r"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>乐铺XR · 电脑端后台</title><link rel="icon" href="/static/logo.png"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{margin:0;background:#0b111a;color:#dce6f2;font:16px/1.6 "Microsoft YaHei",system-ui}
.wrap{max-width:900px;margin:0 auto;padding:26px 18px 60px}
h1{font-size:22px;margin:0 0 6px} .sub{color:#8ea3bd;font-size:14px;margin-bottom:22px}
.card{background:#131c29;border:1px solid #23324a;border-radius:16px;padding:16px 18px;margin-bottom:16px}
label{display:block;color:#8ea3bd;font-size:13px;margin:10px 0 4px}
input[type=text],textarea{width:100%;box-sizing:border-box;background:#0d141f;border:1px solid #2a3a55;
color:#e8f0fa;border-radius:10px;padding:9px 11px;font-size:15px;font-family:inherit}
textarea{min-height:64px;resize:vertical}
.row{display:flex;gap:10px;flex-wrap:wrap} .row>div{flex:1;min-width:180px}
button{cursor:pointer;border:0;border-radius:10px;padding:9px 16px;font-size:15px;font-weight:600;
background:#2f6df6;color:#fff;margin-top:12px}
button.ghost{background:#22314a} button.red{background:#8c2436}
.item{border-top:1px solid #23324a;margin-top:14px;padding-top:14px}
.item:first-child{border:0;margin:0;padding:0}
.tag{display:inline-block;font-size:12px;color:#8cf0ce;background:#122a25;border-radius:6px;padding:1px 7px;margin-left:8px}
.ok{color:#8cf0ce} .bad{color:#ff9aa8}
.bar{position:sticky;bottom:0;background:linear-gradient(#0b111a00,#0b111a 60%);padding:14px 0;
display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.st{color:#8ea3bd;font-size:13px} .st.saved{color:#8cf0ce}
</style></head><body><div class="wrap">
<h1><img src="/static/logo.png" alt="乐铺XR" style="width:34px;height:34px;border-radius:9px;vertical-align:-8px;margin-right:8px"><span id="shop">店</span> · 电脑端后台</h1>
<div class="sub">在这里改店名、上架商品（传模型文件）、改价、删除。改完头显里的人进店就能看到；想让自己的头显也同步，双击 3_把电脑端商品推回头显.bat。</div>
<div style="margin:-6px 0 16px"><button onclick="window.open('/preview','_blank')">👁 预览：头显里长这样</button></div>

<div class="card">
  <label>店铺名</label>
  <div class="row"><div><input type="text" id="sname"></div>
  <div style="flex:0 0 auto"><button onclick="saveName()">保存店名</button></div></div>
</div>

<div class="card">
  <b>卖货渠道（全店一份，商品没单独填链接就用这里）</b>
  <label>闲鱼店铺链接</label><input type="text" id="s_xy" placeholder="https://www.goofish.com/personal?userId=...">
  <label>B站小店 / B站工坊链接</label><input type="text" id="s_bl" placeholder="https://mall.bilibili.com/neul-next/index.html?page=...">
  <div class="row" style="margin-top:10px"><div></div><div style="flex:0 0 auto"><button onclick="saveLinks()">保存渠道链接</button></div></div>
</div>

<div class="card"><b>商品列表</b><div id="list"></div></div>

<div class="card"><b>＋ 添加新商品</b>
  <div class="row"><div><label>商品名</label><input type="text" id="n_title" placeholder="战损头盔"></div>
  <div style="flex:0 0 160px"><label>价格</label><input type="text" id="n_price" placeholder="128"></div></div>
  <label>商品介绍</label><textarea id="n_desc" placeholder="一句话介绍"></textarea>
  <label>闲鱼链接</label><input type="text" id="n_link" placeholder="https://www.goofish.com/item?id=...">
  <label>模型文件（glb / gltf / obj / fbx / vrm / ply / spz / spz4 / sog）</label>
  <input type="file" id="n_file" accept=".glb,.gltf,.obj,.fbx,.vrm,.ply,.spz,.spz4,.sog">
  <div><button onclick="addItem()">上架这件商品</button>
  <span id="msg" style="margin-left:12px"></span></div>
</div>

<div class="bar"><span id="foot" class="sub"></span><span id="st" class="st">改动会自动保存</span>
<button onclick="saveAll()">保存全部</button></div>
</div>
<script>
let items=[];
const $=id=>document.getElementById(id);
async function load(){
  const r=await fetch('/api/catalog'); const d=await r.json();
  items=d.items||[]; $('shop').textContent=d.name; $('sname').value=d.name; const sl=await (await fetch('/shop.json')).json(); $('s_xy').value=sl.xianyu||''; $('s_bl').value=sl.bili||'';
  $('list').innerHTML = items.length? items.map((it,i)=>`
   <div class="item">
     <div class="row"><div><label>商品名</label><input type="text" value="${esc(it.title)}" oninput="items[${i}].title=this.value;touch()"></div>
     <div style="flex:0 0 140px"><label>价格</label><input type="text" value="${esc(it.price)}" oninput="items[${i}].price=this.value;touch()"></div></div>
     <label>商品介绍</label><textarea oninput="items[${i}].desc=this.value;touch()">${esc(it.desc)}</textarea>
     <label>这件自己的闲鱼链接（留空就点“去闲鱼交易”时用上面的全店链接）</label>
     <div class="row"><div><input type="text" value="${esc(it.link)}" placeholder="https://www.goofish.com/item?id=..." oninput="items[${i}].link=this.value;touch()"></div>
     <div style="flex:0 0 auto"><button class="ghost" onclick="tryLink(${i})" style="margin-top:0">打开看</button></div></div>
     <label>摆放（左右/上下/前后，米 · 大小倍数 · 朝向度）</label>
     <div class="row">
       <div><input type="text" value="${numv(it.posX)}" placeholder="左右 0" oninput="items[${i}].posX=num(this.value)"></div>
       <div><input type="text" value="${numv(it.posY)}" placeholder="上下 0" oninput="items[${i}].posY=num(this.value)"></div>
       <div><input type="text" value="${numv(it.posZ)}" placeholder="前后 0" oninput="items[${i}].posZ=num(this.value)"></div>
       <div><input type="text" value="${numv(it.scaleK)}" placeholder="大小 1" oninput="items[${i}].scaleK=num(this.value)"></div>
       <div><input type="text" value="${numv(it.rotY)}" placeholder="朝向 0" oninput="items[${i}].rotY=num(this.value)"></div>
     </div>
     <div class="sub" style="margin-top:6px">模型：${esc((it.path||'').split('/').pop())}
       <span class="tag">${splat(it.path)?'高斯泼溅':'网格模型'}</span></div>
     <button class="ghost" onclick="saveItem(${i})">保存这件</button>
     <button class="red" onclick="delItem(${i})">删除</button>
   </div>`).join('') : '<div class="sub">还没有商品，下面加一件吧</div>';
  $('foot').textContent='共 '+items.length+' 件 · 最多摆 18 件（货架 6 + 前面地台 12）';
}
function esc(s){return (s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;')}
function numv(v){return (v===null||v===undefined)?"":v}
function num(v){if(v===null||v===undefined||v==="")return null;const f=parseFloat(v);return isNaN(f)?null:f}
function splat(p){return /\.(ply|spz|spz4|sog)$/i.test(p||'')}
async function saveLinks(){
  const r=await fetch('/api/shoplinks',{method:'POST',body:JSON.stringify({xianyu:$('s_xy').value,bili:$('s_bl').value})});
  flash(r.ok?'渠道链接已保存':'保存失败'); load();
}
async function saveName(){
  const r=await fetch('/api/name',{method:'POST',body:JSON.stringify({name:$('sname').value})});
  flash(r.ok?'店名已保存':'保存失败'); load();
}
async function saveItem(i){ await saveAll(); }
let tmr=null;
function stamp(){const d=new Date();return d.toLocaleTimeString('zh-CN',{hour12:false})}
function touch(){const s=$('st');s.className='st';s.textContent='改动待保存…';clearTimeout(tmr);tmr=setTimeout(saveAll,1200)}
async function saveAll(){
  clearTimeout(tmr);tmr=null;const s=$('st');
  try{
    const r=await fetch('/api/save',{method:'POST',body:JSON.stringify(items)});
    if(r.ok){s.className='st saved';s.textContent='已保存 '+stamp()+' · 下次打开自动载入';$('foot').textContent='共 '+items.length+' 件 · 最多摆 18 件（货架 6 + 前面地台 12）';}
    else{s.className='st';s.textContent='保存失败'}
  }catch(e){s.className='st';s.textContent='保存失败，检查电脑端黑窗口是否还开着'}
}
function tryLink(i){
  const u=(items[i].link||'').trim()||$('s_xy').value.trim();
  if(!u){alert('这件和“全店链接”都还没填，先粘一条再试');return}
  window.open(u,'_blank');
}
async function delItem(i){
  if(!confirm('删掉「'+items[i].title+'」？'))return;
  clearTimeout(tmr);tmr=null;
  const r=await fetch('/api/save',{method:'POST',body:JSON.stringify(items.filter((_,k)=>k!==i))});
  flash(r.ok?'已删除':'删除失败'); load();
}
async function addItem(){
  const t=$('n_title').value.trim(), p=$('n_price').value.trim();
  const f=$('n_file').files[0];
  if(!t){alert('先写商品名');return}
  if(!f){alert('选一个模型文件');return}
  flash('上传模型中…');
  const up=await fetch('/api/upload?name='+encodeURIComponent(f.name),{method:'PUT',body:f});
  if(!up.ok){flash('模型上传失败');return}
  const r=await fetch('/api/add',{method:'POST',body:JSON.stringify({
     title:t,price:p||'0',desc:$('n_desc').value,link:$('n_link').value,file:f.name})});
  if(!r.ok){flash('上架失败');return}
  $('n_title').value=$('n_price').value=$('n_desc').value=$('n_link').value='';$('n_file').value='';
  flash('已上架'); load();
}
function flash(m){$('msg').innerHTML='<span class="ok">'+esc(m)+'</span>';setTimeout(()=>$('msg').textContent='',2500)}
load();
</script></body></html>"""


def mime_of(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return {
        "json": "application/json; charset=utf-8",
        "glb": "model/gltf-binary",
        "gltf": "model/gltf+json",
        "ply": "application/octet-stream",
        "js": "text/javascript; charset=utf-8",
        "mjs": "text/javascript; charset=utf-8",
        "css": "text/css; charset=utf-8",
        "html": "text/html; charset=utf-8",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "svg": "image/svg+xml",
        "vrm": "model/gltf-binary",
        "wasm": "application/wasm",
    }.get(ext, "application/octet-stream")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, status: int, body: bytes, ctype: str = "application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def _json(self, obj, status=200):
        self._send(status, json.dumps(obj, ensure_ascii=False).encode())

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if p in ("/", "/admin", "/index.html"):
            self._send(200, ADMIN_HTML.encode(), "text/html; charset=utf-8")
            return
        if p in ("/preview", "/preview.html"):
            f = os.path.join(WEB_DIR, "preview.html")
            if os.path.isfile(f):
                self._send(200, open(f, "rb").read(), "text/html; charset=utf-8")
            else:
                self._send(404, "preview missing".encode(), "text/plain")
            return
        if p.startswith("/static/"):
            rel = p[len("/static/"):].replace("\\", "/")
            f = os.path.normpath(os.path.join(WEB_DIR, rel))
            if f.startswith(os.path.normpath(WEB_DIR)) and os.path.isfile(f):
                self._send(200, open(f, "rb").read(), mime_of(f))
            else:
                self._send(404, b"no static", "text/plain")
            return
        if p.startswith("/api/catalog"):
            self._json({"name": shop_name(), "items": read_catalog(),
                        "port": HTTP_PORT, "devShop": DEV_SHOP})
            return
        if p.startswith("/catalog.json"):
            if os.path.isfile(CATALOG):
                body = open(CATALOG, "rb").read()
                print("  → 发目录 %d 字节" % len(body), flush=True)
                self._send(200, body)
            else:
                self._send(404, b"no catalog", "text/plain")
            return
        if p.startswith("/shop.json"):
            self._send(200, json.dumps(shop_links(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
            return
        if p.startswith("/model"):
            qs = urllib.parse.parse_qs(u.query)
            name = os.path.basename(qs.get("f", [""])[0])
            f = os.path.join(MODELS, name)
            if os.path.isfile(f):
                body = open(f, "rb").read()
                print("  → 发模型 %s %.1fMB" % (name, len(body) / 1048576.0), flush=True)
                self._send(200, body, mime_of(name))
            else:
                print("  → 缺模型 %s" % name, flush=True)
                self._send(404, b"no model", "text/plain")
            return
        self._send(404, b"not found", "text/plain")

    def do_PUT(self):
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/api/upload"):
            qs = urllib.parse.parse_qs(u.query)
            name = os.path.basename(qs.get("name", [""])[0]) or "model.glb"
            data = self._body()
            if not data:
                self._json({"ok": False, "err": "empty"}, 400)
                return
            os.makedirs(MODELS, exist_ok=True)
            open(os.path.join(MODELS, name), "wb").write(data)
            print("  ⇧ 收到模型 %s %.1fMB" % (name, len(data) / 1048576.0), flush=True)
            self._json({"ok": True, "name": name})
            return
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        try:
            d = json.loads(self._body() or b"{}")
        except Exception:
            d = {}
        if u.path.startswith("/api/name"):
            n = (d.get("name") or "").strip() or "我的小店"
            os.makedirs(SHOP_DIR, exist_ok=True)
            open(NAME_FILE, "w", encoding="utf-8").write(n)
            print("  ✎ 店名改成「%s」" % n, flush=True)
            self._json({"ok": True})
            return

        if u.path.startswith("/api/shoplinks"):
            write_links((d.get("xianyu") or "").strip(), (d.get("bili") or "").strip())
            print("  ✎ 已保存卖货渠道链接", flush=True)
            self._json({"ok": True})
            return
        if u.path.startswith("/api/save"):
            items = d if isinstance(d, list) else d.get("items", [])
            write_catalog(items)
            print("  ✎ 已保存商品 %d 件" % len(items), flush=True)
            self._json({"ok": True})
            return
        if u.path.startswith("/api/add"):
            name = os.path.basename(d.get("file") or "")
            if not name:
                self._json({"ok": False, "err": "no file"}, 400)
                return
            items = read_catalog()
            items.append({
                "title": d.get("title") or name,
                "price": d.get("price") or "0",
                "desc": d.get("desc") or "",
                "link": d.get("link") or "",
                "path": DEV_SHOP + name,
                "idx": len(items),
            })
            write_catalog(items)
            print("  ＋ 上架「%s」 模型=%s" % (d.get("title"), name), flush=True)
            self._json({"ok": True})
            return
        self._send(404, b"not found", "text/plain")

    def log_message(self, fmt, *args):
        pass


def serve_http():
    srv = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Handler)
    print("HTTP  %d 已就绪（后台 http://127.0.0.1:%d/admin）" % (HTTP_PORT, HTTP_PORT), flush=True)
    srv.serve_forever()


def serve_discovery():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", UDP_PORT))
    while True:
        try:
            data, addr = s.recvfrom(1024)
        except Exception:
            continue
        if data.strip() == (MAGIC + " DISCOVER").encode():
            print("  ← 有人找店 %s，已回应" % addr[0], flush=True)
            s.sendto(("%s|%s|%d|PC" % (MAGIC, shop_name(), HTTP_PORT)).encode(), addr)


def serve_voice():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", VOICE_PORT))
    peers = set()
    while True:
        try:
            data, addr = s.recvfrom(4096)
        except Exception:
            continue
        if data[: len(TOKEN)] == TOKEN:
            if addr not in peers:
                peers.add(addr)
                print("  ♪ 有人连上语音 %s（房间共 %d 人）" % (addr[0], len(peers)), flush=True)
            try:
                s.sendto(TOKEN, addr)
            except Exception:
                pass
            continue
        if len(data) >= 320:
            if addr not in peers:
                peers.add(addr)
            for a in list(peers):
                if a == addr:
                    continue
                try:
                    s.sendto(data, a)
                except Exception:
                    peers.discard(a)


def local_ips():
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    # 家用的 192.168.x 排最前，其次 10.x，最后才是虚拟网卡（172.x 之类），公告栏用第一个
    def rank(ip: str) -> int:
        if ip.startswith("192.168."):
            return 0
        if ip.startswith("10."):
            return 1
        if ip.startswith("172."):
            return 3
        return 2
    return sorted(ips, key=rank)


# ---------- 公网：隧道 + 公告栏 ----------
NTFY_TOPIC = "itemshop_rooms_v1"
PUBLIC_URL = {"v": ""}
ID_FILE = os.path.join(SHOP_DIR, "pc_id.txt")


def device_id() -> str:
    try:
        if os.path.isfile(ID_FILE):
            s = open(ID_FILE, encoding="utf-8").read().strip()
            if s:
                return s
    except Exception:
        pass
    s = "pc-" + uuid.uuid4().hex[:10]
    try:
        open(ID_FILE, "w", encoding="utf-8").write(s)
    except Exception:
        pass
    return s


def start_tunnel():
    """用 ssh 起一条 serveo 隧道，把公网 https 地址抓出来；没有 ssh 就只做局域网"""
    ssh = shutil.which("ssh") or r"C:\WINDOWS\System32\OpenSSH\ssh.exe"
    while True:
        try:
            print("  ☁ 正在申请公网地址…", flush=True)
            p = subprocess.Popen(
                [ssh, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=NUL",
                 "-o", "ServerAliveInterval=30", "-R", "80:127.0.0.1:%d" % HTTP_PORT, "serveo.net"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                encoding="utf-8", errors="replace",
                creationflags=(0x08000000 if os.name == "nt" else 0),   # 不弹黑窗口（pythonw 下 ssh 会自带一个）
            )
            for line in p.stdout:
                m = re.search(r"https://[A-Za-z0-9\-\.]+serveousercontent\.com", line)
                if m:
                    PUBLIC_URL["v"] = m.group(0).rstrip("/")
                    print("  ☁ 公网地址：%s" % PUBLIC_URL["v"], flush=True)
            print("  ☁ 公网隧道断了，10 秒后重连…", flush=True)
        except Exception as e:
            print("  ☁ 公网隧道起不来：%s（只能局域网）" % e, flush=True)
        PUBLIC_URL["v"] = ""
        time.sleep(10)


def announce_loop():
    """每 50 秒把自己挂到公网公告栏，谁开着头显 App 都能搜到"""
    dev = device_id()
    url = "https://ntfy.sh/" + NTFY_TOPIC
    while True:
        try:
            ips = local_ips()
            body = json.dumps({
                "id": dev,
                "name": shop_name() + " · 电脑",
                "ip": ips[0] if ips else "",
                "port": HTTP_PORT,
                "url": PUBLIC_URL["v"],
                "ts": int(time.time()),
            }).encode()
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": "text/plain; charset=utf-8"})
            urllib.request.urlopen(req, timeout=8).read()
        except Exception as e:
            print("  ☁ 公告失败：%s" % e, flush=True)
        time.sleep(50)


def main():
    os.makedirs(MODELS, exist_ok=True)
    print("=" * 50)
    print(" 欢乐店铺 PC · 电脑当服务器")
    print(" 店名：%s" % shop_name())
    print(" 后台：http://127.0.0.1:%d/admin" % HTTP_PORT)
    print(" 本机 IP：%s" % (", ".join(local_ips()) or "没查到"))
    print(" 商品：%s" % CATALOG)
    print(" 模型：%s" % MODELS)
    print(" 头显里点“进别人的店”就能进来；这个窗口别关。")
    print("=" * 50, flush=True)
    threading.Thread(target=serve_discovery, daemon=True).start()
    threading.Thread(target=serve_voice, daemon=True).start()
    threading.Thread(target=serve_http, daemon=True).start()
    threading.Thread(target=start_tunnel, daemon=True).start()
    threading.Thread(target=announce_loop, daemon=True).start()
    try:
        while True:
            threading.Event().wait(3600)
    except KeyboardInterrupt:
        print("已关闭")


if __name__ == "__main__":
    main()
