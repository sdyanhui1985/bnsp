# 域名、ICP 与微信分享上线清单

本清单用于把当前 IP 站点迁移到正式域名。域名注册、ICP 备案、DNS 和服务商实名认证需要运营主体自行办理；代码侧已经支持动态分享标题、描述、分享封面和 `og:*` 元数据。

## 1. 域名与 DNS

1. 准备一个已实名认证的域名，完成域名注册商账号实名。
2. 在云厂商完成 ICP 备案；备案期间域名通常不能对外提供 Web 服务。
3. 添加 DNS A 记录指向 `49.235.189.18`；如使用 CDN，再按 CDN 要求配置 CNAME 和回源。
4. 申请域名 HTTPS 证书（建议 90 天以上自动续期），替换当前 IP 证书。

## 2. Nginx

1. 在 `server_name` 中加入正式域名和 `www`（如使用）。
2. 将 `ssl_certificate` / `ssl_certificate_key` 指向域名证书。
3. 将 HTTP 80 的跳转目标从 IP 改为域名。
4. `nginx -t` 通过后 `systemctl reload nginx`。
5. 确认 `/demo-static/share-cover.png` 可公网访问，`/files/demo` 不应再直接暴露。

## 3. 应用配置

1. 保持 `PUBLIC_SITE=1`、HTTPS、`--proxy-headers`。
2. 分享页使用当前请求的域名生成 `og:url` 和 `og:image`；绑定域名后应使用新域名访问，不要继续用 IP 测试分享效果。
3. 短信登录接入正式网关后，在 `/etc/bnsp/sms.env` 配置 `SMS_GATEWAY_URL`、`SMS_GATEWAY_TOKEN`，并移除 `SMS_DEFAULT_CODE` / `SMS_DEFAULT_CODE_EXPIRES_AT`。

## 4. 微信分享

1. 用微信内置浏览器打开分享链接，确认标题、描述和封面图可显示。
2. 微信分享卡片通常读取页面的 `og:title`、`og:description`、`og:image`；若微信版本未展示，可在微信内使用“发送给朋友”或复制链接。
3. 用正式域名重复测试登录、拍照、9:16 裁切、生成结果、下载和分享页。
4. 如需更稳定的微信内分享体验，可后续接入公众号 JS-SDK；当前实现不依赖公众号。

## 5. 上线前确认

- [ ] 域名 ICP 备案完成
- [ ] DNS 解析到服务器
- [ ] 域名证书自动续期
- [ ] Nginx 配置新域名
- [ ] 微信内分享卡片验证
- [ ] 短信网关正式启用，体验码已关闭/到期
- [ ] 隐私政策、用户协议和运营主体信息已替换
