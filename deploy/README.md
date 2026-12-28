# bnsp 公网 H5 部署（腾讯云）

更新日期：2026-12-22

## 当前公网地址

- **https://49.235.189.18/**（根路径直接打开 4 步 H5 主页面）
- 分享页：`https://49.235.189.18/demo/share/{job_id}`
- 页面已验证：HTTPS 可访问，`/docs`、`/jobs`、`/ledger`、`/admin`、`/openapi.json` 对外返回 404。
- 2026-12-19 前端改版：桌面端一屏显示四步并隐藏滚动条，移动端使用原生滑动并隐藏滚动条；标题区使用广州迎春花市图 `assets/scenes/gd_guangzhou_huashi.jpg` 作为背景，分享页也同步适配为桌面双栏布局。
- 2026-12-19 进度条：角色换装、视频生成的阶段和百分比由后端进度字段驱动；后端用 `websockets` 连接 ComfyUI `/ws` 读取采样 progress，`requirements.txt` 已加入 `websockets>=12`。
- 2026-12-19 16:9 / 角色高清：上传照片、换装照和场景照统一 16:9（上传与场景自动裁切）；角色结果可点击放大、可二次高清（Real-ESRGAN 2×）；H3 成片改为 864×480 横屏，H3 输出和参考图保持一致比例。
- 2026-12-19 公网复测：角色 1360×765、二次高清 2720×1530，10 秒 16:9 成片 864×480 / 10.125 秒完成。
- 2026-12-20 角色生成支持电脑摄像头拍照；上传照片、摄像头拍照和上传场景图改为手动 16:9 裁切（拖动定位 + 滑块缩放），不再自动裁切。
- 2026-12-20 恢复 9:16 竖屏：按微信聊天/朋友圈/视频号传播场景，恢复 480×864 成片；上传/拍照/场景手动裁切框改为 9:16，服装参考图、去头服装参考图和场景图恢复 9:16；摄像头、手动裁切、放大查看和二次高清功能保留。
- 2026-12-20 最新代码发布：新增手机号登录门禁与登录页（`/login`）；创作入口需登录，旧分享链接保持公开。线上尚未配置 `/etc/bnsp/sms.env`，短信验证码暂不可用（按用户要求先直接发布代码）。
- 2026-12-20 服装库与景点库扩充：服装 28 套（新增蒙古族、维吾尔族、东北大花棉袄、山东省服花棉袄男女各 1 套）；景点 31 处（新增大陆其余 25 个省级行政区各 1 个特色景点），景点库改为每页 9 处分页；静态版本 `20261220-catalog`。
- 2026-12-22 安全与体验改进：短信体验码改为环境变量 + 过期时间，必须先获取验证码并通过限流；演示任务元数据持久化，新增“我的作品”、任务恢复、视频串行队列/预计时间、失败重试；角色/视频改为登录账号独占访问，`/files/demo` 不再直出；作品和账号注销可删除文件；新增隐私政策/用户协议；分享页支持动态标题、描述和微信封面；服装/景点支持搜索、分类/地区筛选，修复直辖市显示。
- 2026-12-22 视频分辨率选项：第 4 步新增 480×864（默认）、576×1024、864×1536 三档，任务/重试/作品/分享页同步保存展示；本机实测 576×1024 约 11 分钟、864×1536 约 39 分钟，高分辨率任务的等待时间与预计时间分档，`COMFY_STEP_TIMEOUT_S` 默认提高至 3600 秒；静态版本 `20261222-c`。
- 2026-12-22 节日专题分类：登录成功后进入 `/themes`，用代表图选择“拜年专题”（`/demo`）或新增的“圣诞专题”（`/demo/christmas`）；圣诞专题新增 4 套圣诞服装、4 个圣诞场景、24 条圣诞寄语与中性节日动作，主视觉、标题、分享文案/OG 图按专题切换；静态版本 `20261222-d`。
- 2026-12-22 登录落地兜底：登录成功后写入 5 分钟有效的 `bnsp_theme_pending` 标记；即使浏览器继续使用旧登录页缓存并跳往 `/demo`，服务端也会将本次登录导向 `/themes`，进入专题页或圣诞页后清除标记。
- 2026-12-22 视觉升级（`20261222-night1`）：登录页、节日专题页、创作页和隐私/协议阅读页换用夜景灯饰与摄影棚风格；新增 `studio.css`、`reading.css`、`themes/night.webp`、`themes/spring.png`、`themes/winter.png`、`themes/greeting.png`、场景 WebP 缩略图和圣诞服装 WebP 缩略图；专题分类页使用 `themes.css?v=20261223-fit`。
- 2026-12-28 增量发布：同步 `app/` 下 8 个模块（`auth/config/demo/ledger/main/models/quotes/store`）、新增目录与模板 `app/templates/demo.html`（新春与圣诞共用一份结构，`{{TOKEN}}` 由服务端渲染）、以及 10 个 `app/static/` 文件；`requirements.txt` 与 `workflows/` 当日无改动未上传，`data/`、`/etc/bnsp/sms.env`、`/etc/nginx/nginx.conf` 均未触碰；部署前备份在 `/opt/bnsp/backups/bnsp_program_20261228_211738.tar.gz`（app + workflows + requirements）。
- 最近一次完整重新发布：2026-12-25 14:26（程序、静态资源、工作流和文档整体覆盖；`/opt/bnsp/data` 保留；旧程序备份在 `/opt/bnsp/backups/bnsp_program_20261225_142652.tar.gz`）。

## 架构

```
浏览器（HTTPS）
   ↓ 443/80
Nginx（TLS 终止、限流、屏蔽内部接口）
   ↓ 127.0.0.1:8000
uvicorn + app.main:app（腾讯云控制面）
   ↓ 127.0.0.1:8188
SSH 隧道（bnsp-adl-tunnel.service）
   ↓ 11431
AutoDL ComfyUI（Qwen 换装 / Qwen3-TTS / MiniMax H3）
```

腾讯云主机：`49.235.189.18`（TencentOS Server 3.3，2GB 内存，无 GPU）。
GPU 推理仍在 ADL（`connect.bjb2.seetacloud.com:11431`），通过 SSH 密钥认证建立隧道。

## 服务器上的文件和配置

- 项目目录：`/opt/bnsp`
- Python 虚拟环境：`/opt/bnsp/venv`
- 运行数据：`/opt/bnsp/data`（角色图、成片、配音、SQLite 数据库）
- 主站服务：`/etc/systemd/system/bnsp-site.service`
- ADL 隧道：`/etc/systemd/system/bnsp-adl-tunnel.service`
- ADL 认证密钥：`/root/.ssh/id_ed25519_bnsp`（公钥保存在 `deploy/bnsp-adl-key.pub`；私钥只在服务器上）
- Nginx：`/etc/nginx/nginx.conf`（备份文件：`deploy/nginx.conf`；服务器原配置已另存 `/etc/nginx/nginx.conf.bak-*`）
- Nginx 配置片段：`/etc/nginx/conf.d/` 当前为空，全部配置集中在 `nginx.conf`
- 证书：`/etc/letsencrypt/live/49.235.189.18/`
- 证书续期：`/etc/cron.d/bnsp-certbot`

## 服务管理

```bash
systemctl status bnsp-site bnsp-adl-tunnel nginx
systemctl restart bnsp-site
systemctl restart bnsp-adl-tunnel
systemctl reload nginx
journalctl -u bnsp-site -f
journalctl -u bnsp-adl-tunnel -f
```

ADL 隧道是否正常：

```bash
curl -sS --max-time 10 http://127.0.0.1:8188/system_stats | head -c 200
```

## HTTPS 证书

本项目当前没有自己的域名，使用 **Let's Encrypt IP 地址证书**（SAN 为 `49.235.189.18`）：

- 有效期 160 小时（约 6 天），到期自动续期。
- Certbot 5.12.1 安装在 `/opt/certbot-venv`。
- 使用 `--preferred-profile shortlived --webroot -w /var/www/certbot`，Nginx 的 80 端口提供 ACME 校验路径。
- Certbot 证书说明：`/etc/letsencrypt/renewal/49.235.189.18.conf`（`authenticator = webroot`）。
- 自动续期 Cron：每天 03:17、15:17 执行 `certbot renew --quiet --deploy-hook "systemctl reload nginx"`，日志在 `/var/log/bnsp-certbot.log`。
- Certbot 对 10 天内到期的证书会在约一半有效期时续期；当前证书 2026-12-25 到期。
- 用 `--dry-run --no-random-sleep-on-renew` 已测试模拟续期成功。

如果之后绑定正式域名并完成备案，建议换用 90 天域名证书，并把下面 Nginx 配置里的证书路径和 HTTP 跳转地址改成域名。

## 访问控制和限流

- Nginx 对 `/demo/role` 限制为每 IP 每分钟 12 次（burst 3），对 `/demo/generate` 限制为每 IP 每分钟 4 次（burst 2）。
- Nginx 对外屏蔽 `/jobs`、`/ledger`、`/admin`、`/docs`、`/redoc`、`/openapi.json`。
- 应用进程设置 `PUBLIC_SITE=1`，FastAPI 自带的文档接口关闭。
- 创作入口要求手机号登录，已生成视频的分享链接对亲友公开。短信服务配置见下文。

## 上线验证（2026-12-19）

- 公网 `https://49.235.189.18/` 与 `/demo` 均返回 200；`/docs`、`/jobs`、`/openapi.json` 返回 404。
- 通过公网上传 `test/test1.jpeg` + m01，角色接口约 46 秒完成，保留原脸和发型；结果保存为 `data/outputs/public_role_verify.png`。
- 无头 Edge 通过公网完成第 1–3 步，`isSecureContext=true`，麦克风录制 6 秒成功并可试听；截图 `data/outputs/public_ui_step3_record.png`。
- 通过公网提交了一条 10 秒成片（默认 40 字寄语、广州迎春花市、男声稳重、拱手拜年）：任务 `0d094f0c38b548ea8c687b6787c79e96` 完成；成片 10.125 秒、配音 8.7 秒、尾部静音约 1.86 秒，较旧 24 字版本约 3.99 秒的静音明显缩短。文件拉回本机为 `data/outputs/public_final_10s.mp4`。
- 公网分享页和 `meta` 接口在服务重启后仍可访问；视频文件通过 `/files/...` 正常下载。
- 生产站点仍保留 40 字上限；若要进一步压缩最后约 1.9 秒静音，需要放宽上限并补测 TTS 超时风险，或调整 TTS 语速。
- 响应式复测（2026-12-19）：首页在 1920×1080、1440×900、1366×768、1280×720、1024×768 下均无页面滚动条；390×844 使用浏览器原生纵向滑动且无横向溢出；分享页 1366×768 一屏显示、390 宽无横向溢出。
- 进度条复测（2026-12-19）：公网角色更新 10→11→31→52→95→100；公网 37 字、10 秒视频任务 `bceb616a464a47379944fda7a7fd1e60` 的进度为 2→5→8→15→16/17/18（加载缓升）→19→23/…/95→100，约 414 秒完成；两处进度条均在完成后收起。

## 发布更新流程

本机（D 盘）修改后：

```powershell
# 1. 重新打包（不包含本机 data、test；含 deploy 说明文件也可一并上传）
cd D:\AI\bnsp
tar -czf data\deploy\bnsp_site.tar.gz app assets workflows docs scripts deploy requirements.txt .env.example

# 2. 上传到腾讯云（可继续使用本机现有的 Python/paramiko 脚本，或 scp）
# 3. 腾讯云上解压、安装依赖、重启服务
cd /opt/bnsp
tar -xzf bnsp_site.tar.gz
chmod -R u+rwX app assets workflows docs scripts deploy
venv/bin/pip install -r requirements.txt
systemctl restart bnsp-site
```

注意：

- **不要在正在生成视频或角色时重启 `bnsp-site`**，当前任务状态保存在内存中，重启会中断任务。
- 更换 Nginx 配置前先执行 `nginx -t`；配置模板见 `deploy/nginx.conf`。
- 服务器上的 `data` 目录不能随意覆盖或删除，里面有用户生成文件。

## 2026-12-28 部署与修复记录

- 部署顺序：先读 `deploy/README.md` 核对服务器现状，再备份 `/opt/bnsp/backups/bnsp_program_20261228_211738.tar.gz`，随后只上传当日改动文件（19 个，md5 与本地一致），最后重启并验证。
- 页面渲染方式变化：`/demo` 与 `/demo/christmas` 改为共用 `app/templates/demo.html`，由 `demo._render_demo_page` 替换 `{{TOKEN}}` 后返回；该目录不在 `/demo-static` 挂载范围内，未渲染的模板不会被静态暴露。
- 修复 1（关闭阶段报错）：`app/worker.py` 的 `Worker` 继承 `threading.Thread`，原先把事件存成 `self._stop`，覆盖了 `Thread._stop()`，Python 3.12 上 `worker.join()` 会抛 `TypeError: 'Event' object is not callable`，导致 `Application shutdown failed`，`lifespan` 收尾的 `client.close()`、`store.close()` 不执行。已改名为 `self._stop_event`（5 处引用同步修改）。修复后重启日志为 `Application shutdown complete.`，无异常。
- 修复 2（旧模板副本残留）：`/opt/bnsp/app/static/demo.html`、`christmas.html` 是 12-22 旧版页面，新代码不再读取，但此前仍可匿名访问。已先归档到 `/opt/bnsp/backups/stale_static_20261228/` 再从 `app/static/` 删除；现在 `https://49.235.189.18/demo-static/demo.html` 与 `/demo-static/christmas.html` 返回 404，`studio.css`、`demo.css`、`demo.js`、`title.png` 等仍为 200。
- 复测结果：`/health`、`/login` 返回 200；未登录访问 `/themes`、`/demo`、`/demo/christmas` 为 303 跳登录；HTTPS 登录后 `/themes` 200、`/demo` 200（标题“拜年视频生成”）、`/demo/christmas` 200（标题“圣诞祝福视频生成”），页面无 `{{` 残留；`/docs`、`/jobs`、`/ledger`、`/admin`、`/openapi.json` 仍对外 404。

## 仍需补齐的正式上线项

1. **域名、ICP 备案和品牌证书**：IP 地址证书 6 天一跳，适合当前过渡；正式对外推广需要绑定域名并完成中国大陆 ICP 备案。迁移步骤见 `domain-icp-checklist.md`。
2. **用户配额**：目前增加了视频串行队列和体验码限流，但还未按账号设置每日生成次数/并发配额。
3. **隐私与数据留存**：已实现 7 天自动清理、按作品删除、注销账号删除、隐私政策和用户协议；仍需补充运营主体信息并做正式法务审核。生成内容标识仍需结合正式发布渠道补充。
4. **安全加固**：当前服务器允许 root 密码登录；建议改为 SSH 密钥登录、限制 22 端口来源，并定期更新系统包。后续如绑定域名，只开放 80/443。
5. **生成时长**：15 秒 / 20 秒仍未开放；开放时需同步放宽寄语字数上限、补充更长预置文案，并验证 H3 的更长片段生成与拼接。


## 手机号登录与短信配置

在项目根目录运行 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`，
访问 `http://127.0.0.1:8000/`。开发环境默认本机测试模式，点击获取验证码可看到临时测试码，
不发送短信。本地账号在 `DATA_DIR/accounts.local.sqlite3`，正式账号在 `DATA_DIR/accounts.sqlite3`。
首次验证后自动创建账号；验证码有效期 5 分钟、最多尝试 5 次，登录有效期 7 天。

正式部署使用 HTTPS 和 `PUBLIC_SITE=1`。`deploy/bnsp-site.service` 已通过
`EnvironmentFile=-/etc/bnsp/sms.env` 加载进程环境；仅复制 .env.example 不会加载配置。
接入正式短信网关时设置以下三个变量后重启应用：

```ini
SMS_MODE=gateway
SMS_GATEWAY_URL=https://sms.example.com/send
SMS_GATEWAY_TOKEN=替换为网关令牌
```

网关接收 HTTPS POST，Authorization 为 Bearer 令牌，请求 JSON 示例：
`{"phone":"13900000001","code":"012345","ttl":300}`。网关负责选择短信模板和签名，
成功需返回 2xx 及 `{"success":true}`。未开通网关时公网不返回测试码。
同一号码 60 秒内只能发送一次，24 小时最多 10 次；每个 IP 每小时最多 30 次。
正式环境需保留 DATA_DIR 中的账号数据库，勿将本机测试数据打包上线。

临时体验模式：只有显式配置了 `SMS_DEFAULT_CODE` 和
`SMS_DEFAULT_CODE_EXPIRES_AT`、且未配置短信网关时才启用。用户必须先点击
“获取验证码”（走 60 秒/24 小时/每 IP 限流），再输入体验码；不会返回测试码。
短信网关配置完整后，体验码自动失效，不需要删除环境变量。当前临时体验码为
`851104`，到期时间暂定 `2027-03-31T23:59:59+08:00`，正式推广前应接入短信网关。
