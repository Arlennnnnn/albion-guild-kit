# Albion Guild Kit

中文 | [English](README.en.md)

《阿尔比恩 Online》公会管理系统：KOOK / Discord 机器人、管理后台、成员网站。

**现状：测试版。** 从一个亚服公会长期在用的系统整理而来；这份开源版还没有在真实的 KOOK / Discord 服务器和 Linux 上完整跑过，先用 `main.py demo` 试，再接自己的公会。

## 能做什么

- **MASS：** 发布活动、成员选位报名、排位、签到、封存
- **补装：** 按官方死亡记录申请、审核、价格参考、补装箱
- **战报：** 自动同步公会战报、合并场次、击杀记录
- **账本：** 公会币、出勤奖励、虹吸能量
- **成员：** 名册同步、角色绑定、网站账号
- **其他：** 视频复盘、拍卖、抽奖、战卡、语音统计
- **公会岛：** 成员站的 3D 海岛版，点建筑进各个功能，还能骑龙、环岛划船赛、浮空水道和冲浪；划船有公会排行榜。旗帜和标志显示你的公会英文名
- 成员站有简中、繁中、英、泰、韩、越 6 种语言，后台有中英两种

## 先看看效果（不需要令牌）

需要 Python 3.11 或更新的版本。

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      (Linux：.venv/bin/pip)
.venv\Scripts\python main.py demo                  (Linux：.venv/bin/python)
```

窗口里会显示后台地址和成员站登录方法，成员和战报全是虚构的。登录后选“公会岛”就能进岛，也可以直接打开 `/island/`。

![公会岛](web/icons/VERSION_ISLAND.png)

## 给自己的公会用

1. 把 `config.example.toml` 复制成 `config.toml`，填公会名、区服和想显示的名字。公会 ID 这样查：`python tools/find_guild.py 公会名 asia`
2. 在 [KOOK 开发者中心](https://developer.kookapp.cn) 建一个机器人，连接方式选 WebSocket，把令牌存进 `secrets/kook.token`（只有一行）。Linux 上还要 `chmod 600 secrets/kook.token`
   再把你们 KOOK 服务器的 ID 填进 `[kook] server_id`（KOOK 设置里打开开发者模式，右键服务器图标可以复制）。**必填**：机器人只听这个服务器的命令，别人把它拉进自己的服务器也用不了
3. `python main.py check`，没有报错再运行 `python main.py run`
4. 后台地址在 `data/打开公会后台.url` 里，只有本机能打开。进后台后先同步公会名册
5. 要用 Discord，先在 [Discord 开发者后台](https://discord.com/developers/applications) 建机器人并打开 **Message Content Intent**，填好 `[discord]` 后另开一个窗口运行 `python main.py discord`

## 放到服务器上

两个网站只监听 `127.0.0.1`，前面要放一个 HTTPS 反向代理（比如 nginx）：成员站域名转到 8788，后台域名转到 8765。代理必须**覆盖**而不是追加这几个请求头：

```
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-For $remote_addr;
```

然后在 `config.toml` 里填 `admin_url` 和 `member_url`。

## 数据和安全

- 所有数据都在 `data/`，请每天备份
- `config.toml`、`secrets/`、`data/` 已写进 `.gitignore`，不要提交，也不要发给别人
- 发现安全问题请不要直接公开，到本仓库的 Security → Report a vulnerability 私下提交

## 已知限制

- 目前必须有 KOOK：后台和成员站由 KOOK 机器人的进程启动，只用 Discord 的公会暂时跑不了整套，Discord 只能作为第二个机器人
- 只有亚服经过长期实际使用，欧服和美服的接口地址已写好但没有实测
- 出勤口径按大型公会战设定（整场至少 100 人、本公会至少 20 人），在 `app/zvz_policy.py` 里改
- 公会岛只在电脑上开放，要能用 WebGL 2 的显卡；手机和平板自动用经典版。划船成绩由浏览器上报，只适合当荣誉榜，别拿来发奖
- 岗位、补装和奖励规则来自一个实际公会的习惯，不一定适合你

## 测试

`python tools/run_tests.py`

## 许可

代码按 [GNU AGPL-3.0](LICENSE) 开放：可以自由使用、修改和分发；如果你把改过的版本架成网站或机器人给别人用，也要把改过的源码提供给他们。

第三方代码、字体、游戏素材和数据接口不在这个许可范围内，见 [NOTICE.md](NOTICE.md)。
