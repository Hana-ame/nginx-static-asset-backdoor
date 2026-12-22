import shutil, time, sys
p = "/etc/nginx/sites-enabled/exhentai.conf"
s = open(p).read()
marker = "include /etc/nginx/conf.d/addon/static-asset.conf;"
if marker in s:
    print("already patched")
    sys.exit(0)
idx = s.find("server_name ex.moonchan.xyz")
if idx < 0:
    print("no ex server_name")
    sys.exit(1)
anchor = "include /etc/nginx/conf.d/addon/v2ray.conf;"
j = s.find(anchor, idx)
if j < 0:
    print("no anchor")
    sys.exit(2)
bak = p + ".bak-" + time.strftime("%Y%m%d%H%M%S")
shutil.copy2(p, bak)
j2 = j + len(anchor)
s2 = s[:j2] + "\n    " + marker + s[j2:]
open(p, "w").write(s2)
print("patched; backup=" + bak)
