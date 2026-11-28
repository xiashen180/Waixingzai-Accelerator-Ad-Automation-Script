# 外星仔加速器 · 看广告领时长自动化

> Windows 上跑一个脚本，在 **MuMu 模拟器**里把外星仔当天的「看广告 领时长」三档额度
> （9 + 3 + 9 次，合计 6 小时可暂停时长）自动刷满，刷完自己收工。

- 原理：**广告 Activity 存活够 15 秒，把宿主主界面拉回前台就会发奖**。脚本不识别广告内容、
  不点任何领奖按钮，所以快手 / 倍孜 / 穿山甲 / sigmob 换哪家都不影响。
- 判定：**全部走后端接口**（`watchCnt` 今日已完成次数），不读界面文案。读不到就停，不猜。
- 形态：点按钮 → 等 16 秒 → `am start` 回主界面 → 查接口核对 → 下一轮。

本项目是 [Sumter39/etalien-toolkit](https://github.com/Sumter39/etalien-toolkit) 的**模拟器端**
（`adwatch`）分支：去掉了 PC 端时长守护，补了环境自检、设备 ID 的免提权推导，以及几处
真机踩出来的修复（详见 [docs/改动说明.md](docs/改动说明.md)）。

---

## 一、前置条件（缺一不可）

| # | 条件 | 说明 |
|---|---|---|
| 1 | Windows 10 / 11 | 脚本用 `adb` + `MuMuManager.exe` 驱动模拟器 |
| 2 | **MuMu 模拟器**（12 / 15 均可） | 目录结构是 `nx_main\MuMuManager.exe`、`nx_main\adb.exe` |
| 3 | 模拟器里装好**外星仔 App 并登录** | 用你自己手机同账号登录；`个人中心 → 设置` 里确认「看视频免费玩」是开启的 |
| 4 | 模拟器里装了 **KernelSU 或 Magisk** | 提供 `resetprop`。脚本要把机型伪装成 OnePlus 并注入 OAID，否则广告**无填充** |
| 5 | Python 3.8+ | 依赖只有 `uiautomator2`（自带 adbutils），见 `requirements.txt` |
| 6 | 外星仔 **PC 客户端**装过（只需一次） | 只用它的 `shared_preferences.json` 算设备 ID `dvc`；不需要它运行，也不需要管理员 |

> 第 4 条是最容易卡住的一条：MuMu 默认伪装成 `vivo`/`xiaomi`，这些品牌没有配套 OAID 服务，
> 广告 SDK 拿不到 OAID 就会一直「无填充」。伪装成 OnePlus 后 SDK 会走 OPPO 路径直接读
> `persist.oaid`，脚本每次运行都会自动注入（MuMu 重启会把 `ro.product.*` 还原，所以每次都要刷）。

---

## 二、快速开始

```powershell
git clone https://github.com/xiashen180/etalien-adwatch.git
cd etalien-adwatch

# 1) 虚拟环境 + 依赖
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) 配置：复制模板，填模拟器路径
copy config.example.json config.json
notepad config.json

# 3) 拿设备 ID（从 PC 客户端的本机指纹算，不需要管理员）
.\.venv\Scripts\python.exe src\tools\etapi.py dvc

# 4) 自检：11 项逐条给结论
.\.venv\Scripts\python.exe src\tools\doctor.py

# 5) 先只探测界面，确认找得到「看广告 领时长」入口
.\.venv\Scripts\python.exe src\scripts\adwatch.py --dry-run

# 6) 正式跑
.\.venv\Scripts\python.exe src\scripts\adwatch.py
```

### 最省事的用法：双击 `一键刷.bat`

自己开好 MuMu、点开外星仔，然后双击仓库根目录的 **`一键刷.bat`**：

- 不会去拉起模拟器（你已经开了）
- 跑完**不会关**模拟器，你接着用
- 日志在 `output\adwatch.log`，窗口结束前会停住

> `一键刷.bat` 是 **GBK** 编码（cmd 按 GBK 读批处理，存成 UTF-8 会乱行）。用记事本改完记得
> 「另存为 → ANSI」。

---

## 三、配置文件 `config.json`

`config.json` 被 `.gitignore` 忽略，不会上传。字段全在这：

```jsonc
{
  "mumu_manager": "D:\\MuMu\\nx_main\\MuMuManager.exe",  // 必填
  "adb_path":     "D:\\MuMu\\nx_main\\adb.exe",          // 必填
  "mumu_vmindex": "0",                                   // 必填，多开器里的实例编号
  "serial":       "127.0.0.1:16384",                     // 必填，MuMu 新版 16384，老版 7555
  "oaid":         "00000000-0000-0000-0000-000000000000",// 必填，任意 UUID
  "venv":         "D:\\etalien-adwatch\\.venv",          // 可选，只有 PC 端守护用
  "mumu_boot_timeout": 240,                              // 可选，等模拟器开机秒数
  "client_prefs": ""                                     // 可选，PC 客户端指纹文件路径
}
```

必填项缺失时脚本会直接报错并指出缺哪一项，不会悄悄跑错设备。

---

## 四、命令一览

| 命令 | 作用 |
|---|---|
| `adwatch.py` | 刷满今天额度；已刷满会秒退 |
| `adwatch.py --keep-emulator` | 跑完不关模拟器 |
| `adwatch.py --rounds 3` | 只跑 3 轮（先试水） |
| `adwatch.py --dry-run` | 只 dump 当前界面文本，不点 |
| `adwatch.py --state` | 看今天跑到哪、刷完没（不连模拟器） |
| `adwatch.py --force` | 无视「今天已看完」和每日尝试上限 |
| `adwatch.py --no-update` | 遇到「发现新版本」只收掉弹窗、不安装 |
| `adwatch.py --renew-token` | 只启模拟器读一次 App token 再关掉 |
| `adwatch.py --install` / `--uninstall` | 装 / 卸开机自启（注册表 Run 键） |
| `etapi.py dvc` | 从 PC 客户端指纹算设备 ID 并验证 |
| `etapi.py scan` | 提权读 PC 客户端内存抓 token（要客户端在跑 + UAC） |
| `etapi.py sim` | 模拟器端读一次进度（token / 时长 / 三档 N/M） |
| `etapi.py duration` | 查剩余可暂停时长 |
| `doctor.py` | 环境自检（11 项）；`--no-device` 只查配置和文件 |

三种跑法各取所需：

1. **半自动**：双击 `一键刷.bat`（推荐，模拟器不会被关）
2. **手动**：`adwatch.py --keep-emulator`
3. **全自动**：`adwatch.py --install`，以后每次登录 Windows 自动跑一次，跑完关模拟器

同一天重复触发是安全的：状态记在 `output/adwatch_state.json`（日期 + 是否看完 + 尝试次数），
刷满秒退，没刷满接着补，一天最多 6 次尝试。

---

## 五、它是怎么判断成功/失败的

| 判什么 | 数据来源 |
|---|---|
| 单轮成没成 | `POST /v2/account/pc/ad/config` 的 `watchCnt` 增加（可暂停时长净增作旁证） |
| 今天完没完 | 三档 `watchCnt` 都 ≥ 该档条目数 |

为什么不信界面：界面会滚动、会漏渲染，实测还出现过「提示领取失败、时长却增加了」和
「文案说看完了、其实还差几次」。**读不到接口时就停，不做任何推断** —— 「看不到」不等于「已完成」。

自动处理的分支：开屏/插屏广告（拉回主界面）、版本更新弹窗（下载 + `pm install -r` + 重开）、
广告无填充（单轮重试）、网络瞬断（退避重试）、App 已在跑（强制重启以重读 OAID）。

---

## 六、常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `无广告填充 1010`、`oaid sdk not find` | OAID / 品牌属性没注入成功。跑 `doctor.py` 看第 7、8 项；确认模拟器里有 `resetprop` |
| 按钮变成「点击重试」、怎么点都没广告 | App 启动时读到的机型是旧的（MuMu 重启还原了 `ro.product.*`）。脚本会强制重启 App；手动排查可 `adb shell am force-stop com.etalien.booster` 再开 |
| `getaddrinfo failed` / 接口读不到 | 网络/DNS 还没就绪（常见于开机后、挂/切加速器时）。脚本会退避重试；一直不通就跳过本次，下次登录再补 |
| 模拟器变横屏 | `MuMuManager.exe setting -v 0 -k resolution_mode -val phone.1` |
| 找不到「看广告 领时长」按钮 | 用 `--dry-run` 看界面 dump；按钮文案可能随版本变，改 `src/etalien/adwatch/config.py` 里的 `watch_button` |
| token 失效 / 被踢下线 | 需要在外星仔 App 里手动重新登录一次；脚本会尝试冷启动 App 让它自己续期 |
| 一台机器多个实例 | 一份 `config.json` 对应一个实例；多开就复制一份项目目录 |

跑测试：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s src/test -t src
```

`-t src` 不能省（用例里用的是相对导入）。

---

## 七、已知限制

1. 依赖「广告停留够时间就发奖」这条规律；发奖规则变了要重新实测（但换广告联盟不受影响）。
2. 依赖 App 的界面结构找入口；App 大改版需要更新按钮文案 / 入口路径。
3. 设备 ID `dvc` 与账号绑定：换机、换账号要重跑 `etapi.py dvc`。
4. 单日上限由服务端决定（当前 9 + 3 + 9 次 = 6 小时），脚本只是把额度用满。
5. 只在 Windows + MuMu 上验证过；真机（USB adb）理论上可用，但脚本里的模拟器管理会失效。

## 八、与上游的关系

- 上游：[Sumter39/etalien-toolkit](https://github.com/Sumter39/etalien-toolkit)，MIT。
- 本仓库只取「模拟器端」这一半，保留上游 MIT 许可与署名（见 [LICENSE](LICENSE)）。
- 相对上游的改动见 [docs/改动说明.md](docs/改动说明.md)（设备 ID 推导、resetprop 探测、开屏广告、
  App 重启重读 OAID、网络退避、环境自检）。

## 九、免责声明

- 仅供个人学习与自用，不用于商业用途。
- 自动化操作**可能违反服务条款**，存在被风控的可能；请用你自己的账号，后果自负。
- 仓库里不含任何真实凭据：token 与设备 ID 都在本地生成，存在 `output/`（已被忽略）。
- 使用前请自行确认你所在地区与服务条款是否允许此类自动化。
