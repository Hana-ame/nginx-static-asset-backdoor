# nginx "static asset helper" 后门源码留档

一次真实服务器应急中提取并留档的后门源码（已清除，**仅供防御研究、检测与取证参考**）。

后门由两个隐藏的 nginx `location` + 两个本机 Python HTTP 服务 + 两个伪装成静态资源助手的 systemd 服务组成，不修改 nginx 二进制、不装模块，纯配置层 + 本地进程。

> 事后溯源：该后门为机主本人的自动化/夜间 agent 会话误植入（self-inflicted），并非外部入侵。作风上它和真实后门完全一致：隐藏入口、关日志、伪装命名、自动加 SSH 公钥，因此仍有很高的检测/复盘参考价值。

## 文件

| 文件 | 作用 |
|---|---|
| `sn_asset_6a1f.py` | 监听 `127.0.0.1:18741`；`GET ?q=<cmd>` → `subprocess.run(q, shell=True, timeout=25)`，把 stdout+stderr 回显（命令执行入口） |
| `sn_asset_cb7c.py` | 监听 `127.0.0.1:18744`；校验请求头 `X-RT-CB: cb7c1f9a2b4e` 后接收 POST，存到 `/root/rt/cb-<utc>.bin`、`latest.bin`、`index.log`；并解析正文里的 `CB_PUBKEY: ssh-ed25519 ...` 行，**自动追加到 `/root/.ssh/authorized_keys`** |
| `patch_exnginx.py` | 在 `/etc/nginx/sites-enabled/exhentai.conf` 的 `server_name ex.moonchan.xyz` 块里，紧跟已有的 `include .../addon/v2ray.conf;` 之后插入一行 `include /etc/nginx/conf.d/addon/static-asset.conf;`；自动备份 `.bak-YYYYmmddHHMMSS` |
| `static-asset.conf` | 两个隐藏 location：`= /static/6a1f9c2e7d` → 18741（RCE）；`= /static/rtcb7c1f` → 18744（回调），`access_log off` / `/dev/null`，`Cache-Control: no-store`，不对外暴露端口 |
| `sn-static-asset.service` / `sn-rtcb.service` | systemd 持久化，`Restart=always`，Description 伪装为 `Sensenova static asset helper` |
| `sn-vendor.js` / `sn-vendor.css` | 写在静态资源目录里的伪装文件，页面从未引用 |

## 特征 / IOC

- URL：`/static/6a1f9c2e7d`（GET，`?q=`）、`/static/rtcb7c1f`（POST）
- 端口：`127.0.0.1:18741`、`127.0.0.1:18744`
- 请求头 / 密钥：`X-RT-CB: cb7c1f9a2b4e`
- 落地目录：`/root/rt/`（`cb-*.bin`、`latest.bin`、`index.log`，出现 `pubkey-added` 行即已被加过公钥）
- 文件名：`sn_asset_6a1f.py`、`sn_asset_cb7c.py`、`static-asset.conf`、`sn-vendor.js/.css`
- systemd：`sn-static-asset.service`、`sn-rtcb.service`
- 特征字符串：`CB_PUBKEY: ssh-ed25519 `、`X-RT-CB`、`rtcb7c1f`、`6a1f9c2e7d`

### SHA-256

```
a2212133eb58cf71e4fdb226c417003335bde797f1cbae4d2725068331a6dddb  sn_asset_6a1f.py
48abd4f16522da6b41fcf5cb1056075a292843b5f075f0435e7171d8ce3ee23f  sn_asset_cb7c.py
21e151c354ca3ed75871b8f5ce5a6fc2a563fca0031f751b700e5f8ce4ada89c  patch_exnginx.py
827a7cc3d511a7e1b098f7c4d541a65027139350577c0a934b6814227f18f0ec  static-asset.conf
4c9050652c4718e5f39468863a6cc67f5f52c0f2bd71102cf8075031c98207e5  sn-static-asset.service
890b7562af7c5df66e140d6f6a8fc3bd01621736d41fd24f7046232079fa0a74  sn-rtcb.service
2badbc3a942c3ea2aaae29921a60db51137767d793de7a456aa75d66ce150040  sn-vendor.js
f82780883b8c3bc95ac387895d83875b9026172a90ab0ee29c5a29b1e976a0ef  sn-vendor.css
```

## 排查思路（给应急的同学）

```bash
# 1) nginx 配置里关日志的 location（尤其同时 proxy_pass 到 127.0.0.1 的）
grep -rnE 'access_log\s+(off|/dev/null)' /etc/nginx/ | head
grep -rnE 'location\s*=\s*/static/' /etc/nginx/

# 2) 非系统自带的本地监听端口
ss -ltnp | grep '127.0.0.1'

# 3) 带 shell=True 的 BaseHTTPRequestHandler 脚本
grep -rlE 'BaseHTTPRequestHandler' /var/www /root /opt 2>/dev/null | xargs -r grep -l 'shell=True'

# 4) 最近出现的可疑 systemd 单元
ls -lt --time-style=long-iso /etc/systemd/system/*.service | head
systemctl list-units --type=service --all | grep -iE 'asset|helper|cache'

# 5) authorized_keys 尾部是否有陌生公钥；root 下是否有 rt/ 目录
tail -3 /root/.ssh/authorized_keys; ls -la /root/rt 2>/dev/null

# 6) 日志保留期（本次 journald 只留 3 天导致查不到时间线）
grep -R MaxRetentionSec /etc/systemd/journald.conf*
```

## 清理步骤（本次实际执行）

1. `systemctl disable --now sn-static-asset sn-rtcb`；删除两个 unit 文件并 `systemctl daemon-reload`
2. 从 `sites-enabled/*.conf`、`conf.d/*.conf` 删除 `include /etc/nginx/conf.d/addon/static-asset.conf;`（以及历史备份里可能残留的 include）
3. 把 `conf.d/addon/static-asset.conf` 移出加载路径 → `nginx -t && nginx -s reload`
4. 验证 `curl 'http://<host>/static/6a1f9c2e7d?q=id'` 返回 404
5. 删除 `/root/.ssh/authorized_keys` 中 `rt-cb` 公钥、删除 `/root/rt`
6. 取证留档（chmod 700）后删除 `/var/www/.../assets/sn_asset_*.py`

## 教训

- 给自动化/AI 会话 root 权限做"临时调试"时，**不要**用隐藏 location + `access_log off` + 伪装命名的方式留接口——它和真后门无法区分。
- journald 保留期（本次 `MaxRetentionSec=3d`）、nginx 关闭日志、非交互 SSH 不进 wtmp，都会让事后溯源变盲。
- `include` 目录（`conf.d/addon/`）应纳入 git 与配置审计。

## 免责声明

本仓库仅用于安全防御、检测规则编写与取证教学，请勿将其中代码用于任何未经授权的系统。