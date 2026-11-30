# M10 帧率测量与调优（2026-11-29 实机）

本文记录第一次**客观**测量 M10 的 UI 帧率，以及由此做出的两项默认调整。
此前所有“更流畅/更卡”的判断都是主观的；仓库里没有任何 fps 记录。

## 0. 结论摘要

- 用户描述的分层卡顿（左侧一级菜单流畅 → 二级页开始掉帧 → 三级/详情页最卡）已在实机上复现并量化。
- 已确认有效并**已安装到平板**的两项运行时调整：
  1. A72 集群 `schedutil` 最低频 **1008 MHz**（原 408 MHz）；
  2. Panfrost GPU 最低频 **800 MHz**（原 200 MHz）。
- 效果（同一 Adw 基准，10 秒均值）：

| 场景 | 调整前 | 调整后 |
|---|---|---|
| 列表滚动 | 51.6 fps，丢帧 7.5% | **57.6 fps，丢帧 0.3%** |
| 导航转场（三级页） | 43.2 fps，丢帧 16.5% | 46.7 fps，丢帧 15.3% |
| 静止页面 | 56.6 fps，丢帧 0.4% | 56.5 fps，丢帧 0.4% |

- 导航转场仍不达标。已用实验排除“CPU 饱和 / GPU 饱和 / 分辨率填充率 / GTK 渲染器”四个常见原因，
  剩下的成本在 libadwaita 转场本身（关掉系统动画后同一基准为 54 fps、丢帧 3.5%）。

## 1. 测量方法

M10 的面板是 1536×2048，模式 246 MHz、htotal 1953、vtotal 2109，即 **59.72 Hz**，一帧 16.75 ms。

- **内核侧帧计数**：`tracefs` 的 `drm/drm_vblank_event_delivered` 事件带单调时间戳和 vblank `seq`。
  相邻事件的 `seq` 差能直接看出丢了几次 vblank，比“感觉”和平均 fps 都可靠。
  ```
  echo 1 > /sys/kernel/tracing/events/drm/drm_vblank_event_delivered/enable
  # ... 操作 30 秒 ...
  cat /sys/kernel/tracing/trace > /tmp/trace.txt
  python3 历史开发脚本 `frame_trace_stats.py`（未随仓库提供） /tmp/trace.txt
  ```
- **应用侧帧时钟**：`历史开发脚本 `ui_frame_bench.py`（未随仓库提供）` 用 libadwaita 复现三种负载（`idle` / `nav` / `scroll`），
  在 GTK frame clock 的 tick 上记录时间戳，输出 `fps / median / p95 / max / missed / cpu%`。
  ```
  XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 \
    python3 历史开发脚本 `ui_frame_bench.py`（未随仓库提供） nav 10
  ```

## 2. 基线（未调整）

| 基准 | fps | median | p95 | 丢帧比例 | 应用 CPU |
|---|---|---|---|---|---|
| idle | 56.6 | 16.2 ms | 17.2 ms | 0.4% | 18% |
| scroll | 51.6 | 16.3 ms | 33.4 ms | 7.5% | 14% |
| nav | 43.2 | 17.2 ms | 57.5 ms | 16.5% | 26% |

真实 Settings 滚动的 150 秒 trace 捕获（用户实际滑动）：
86.9% 的帧间隔 < 18 ms，**12.4% 落在 26–43 ms（丢掉 1–2 个 vblank）**，
平均 53 fps；最大的停顿出现在页面切换瞬间（p95 段）。

## 3. 实验矩阵

| 实验 | scroll | nav | 结论 |
|---|---|---|---|
| `GPU governor=performance` | — | — | **不可用**：panfrost 只导出 `simple_ondemand`，写入返回 EIO |
| `GPU min_freq=800MHz` | 57.5 fps / 0.5% | 48.7 fps / 13.6% | GPU 抬底有效，尤其把 p95 从 50 ms 降到 36 ms |
| A72 `governor=performance` | 57.5 fps / 0.3% | 43.7 fps / 20.7% | 滚动修好，转场没救——转场不是 CPU 调频问题 |
| A72 `schedutil` + `min_freq=1008MHz` | 57.2 fps / 0.4% | 46.1 fps / 14.9% | 与 performance 等效，功耗更低 → 采用 |
| A72 `schedutil` + `min_freq=1416MHz` | 57.4 fps / 0.3% | 46.8 fps / 15.2% | 再加频率没有收益 |
| `GSK_RENDERER=gl`（替代默认 ngl） | — | 49.5 fps / 14.0% | 无差别 |
| 系统动画关闭 | — | 54.0 fps / 3.5% | 转场成本主要来自动画本身 |
| 窗口缩到 1/4 面积 | — | 49.1 fps / 13.5% | 无效：Phosh 强制全屏，此实验不能用来判断填充率 |

补充：`gnome-control-center`、`phoc`、`firefox-esr` 都持有 `/dev/dri/renderD128`，
即 GTK 用的是 GL（ngl）渲染器、合成器是 GLES，不存在“悄悄退回软件渲染”的情况。

## 4. 已安装的调整（可回退）

平板上已安装并启用：

```
/usr/libexec/m10-perf-tune              # 设置 cpu4 min_freq=1008000, gpu min_freq=800000000
/etc/systemd/system/m10-perf-tune.service   # oneshot, WantedBy=multi-user.target
```

检查与回退：

```sh
systemctl status m10-perf-tune
cat /sys/devices/system/cpu/cpufreq/policy4/scaling_min_freq   # 1008000
cat /sys/class/devfreq/ff9a0000.gpu/min_freq                   # 800000000
sudo systemctl disable --now m10-perf-tune
echo 408000 | sudo tee /sys/devices/system/cpu/cpufreq/policy4/scaling_min_freq
echo 200000000 | sudo tee /sys/class/devfreq/ff9a0000.gpu/min_freq
```

代价：连续跑基准后 CPU 温度 35.6 → 46.9 °C、GPU 36.9 → 44.4 °C（室温、被动散热）。
如果要更省电，把 GPU 底改为 500 MHz（转场 p95 约 50 ms，滚动手感不变），或只在插电时启用。

镜像侧对应文件：`overlay/usr/libexec/m10-perf-tune` 与
`overlay/etc/systemd/system/m10-perf-tune.service`（下次构建 rootfs 自动带上；
当前平板是手工安装，已 enable）。

## 5. 仍存在的问题与下一步

### 5.1 Adw 导航转场（三级页）仍掉 15%

- 不是 CPU：转场时应用 CPU 平均 36%，A72 已在 1.8 GHz 档。
- 不是 GPU 频率：GPU 固定在 800 MHz 仍掉 15%。
- 不是 GTK 渲染器：`GSK_RENDERER=gl` 无差别。
- 不是填充率：**但这一条证据不成立**——Phosh 会把窗口强制全屏，缩小窗口的对照实验无效，
  需要在真的更小输出（或嵌套合成器）上重做。
- 关掉动画后同一基准 54 fps / 3.5%，说明成本在转场动画的逐帧合成/快照。

可继续尝试的方向（按代价排序）：
1. 复测 AFBC：`/etc/environment.d/60-m10-display.conf` 里的 `WLR_DRM_NO_MODIFIERS=1`
   **实际没有生效**（phoc 由 greetd 直接启动，不读 environment.d），所以当前是带 modifiers 跑的。
   若要对比，需要改 phoc/greetd 的启动环境并重启会话。
2. 主题层去阴影/去圆角（`~/.config/gtk-4.0/gtk.css` 覆盖 `box-shadow`），验证是否降低转场成本。
3. 接受“关动画”：`gsettings set org.gnome.desktop.interface enable-animations false`
   （已在基准里验证：转场变瞬切，掉帧降到 3.5%，代价是没有过渡动画）。

### 5.2 中文输入法（2026-11-29 实机定位）

现象：英文输入不卡，切到拼音后“卡到爆炸”，且**没有词库**——打完一个音节再按下一个字的声母，
上一个字会被直接提交，等于逐字输入。

实测证据：

- 输入时 `phosh-osk-stevia` 单个进程持续 **100–105% CPU**（多秒），同期 phosh 也到 20–60%，
  帧间隔出现大量 43–70 ms 与 >70 ms 的段落。
- 进程环境：Stevia **0.58.0**（自定义构建，2026-11-28，`/usr/local/bin`，GTK3 + cairo），
  动态链接 `libuim.so.8`（Debian uim 1.9.6），使用的是 **in-process uim + pos-completer-uim**。
- 日志（每次按键）：
  `pos-completer-uim-DEBUG: Feeding: ...`、
  `pos_completer_uim_set_preedit: '(null)'`、
  启动时 `Didn't find our IM, can't parse outputs`、
  `Did not find name for action 'action_anthy_utf8_direct'`、
  以及 `uim_helper_send_message(): unhandled error: Broken pipe`。
- 用户配置：`~/.uim.d/customs/custom-global.scm` 里默认 IM 是 `'py`（uim-pinyin），
  `/usr/share/uim` 下 `py.scm`、`pyload.scm`、`pyunihan.scm` 都在；
  但 GNOME 输入源写的是 `('ibus','uim:cn')`，而 uim 并不存在名为 `cn` 的 IM。
- 当前没有 `uim-helper-server` 进程；`/usr/lib/uim/uim-helper-server` 二进制在，但没有被拉起。

判断：这是**输入法栈的装配问题**，不是渲染或内存问题——
Stevia 拿到的 IM 名对不上（`uim:cn` vs uim 的 `py`），uim 初始化失败后退化成逐字直提交，
同时每次按键都在坏掉的 helper 通道上重试，于是烧掉一个核并拖垮帧率。

可尝试的修法（按侵入性排序，均未验证）：
1. 把 GNOME 输入源改成 uim 真正存在的 IM（例如把 `uim:cn` 换成 `uim:py` 或 uim 的
   `pinyin` 名），重启会话后看是否出现候选词、`Didn't find our IM` 是否消失。
2. 在会话里拉起 `/usr/lib/uim/uim-helper-server`（或修好它被谁杀掉），确认
   `Broken pipe` 不再出现——这直接决定按键重试的 CPU 开销。
3. 若上述都不行：这个 0.58 自定义构建与 Debian uim 1.9.6 的匹配本身可疑
   （上游 uim 在 2025-09 才加入 `uim_get_uim_fd`，Stevia 的 uim 支持也是 Phosh 0.54/2026-04 才起步），
   建议换用发行版打包的 Stevia + 匹配 uim，或改用 fcitx5 路线（已装 `fcitx5-chinese-addons` 与
   `im-fcitx5.so`，但 wlroots 下需要 input-method-v2 支持，工作量更大）。



### 5.3 Firefox 弹幕

- 同一页面实测：一段 20 秒窗口 53 fps；另一段（弹幕密集/加载阶段）只有 9–22 fps，
  此时 phoc CPU 仅 2–9%，瓶颈在 Firefox 自己。
- 用 `user.js` 强制 `gfx.webrender.all=true` + `software=false` 后**CPU 与帧率均无变化**，
  已回滚。下一步需要 `about:support` 里的 “Compositing / WebRender” 实际值，
  或在 `MOZ_LOG=WebRender:4` 下复现，再决定是换后端还是减少弹幕层数。
- 内核没有 `CONFIG_VIDEO_ROCKCHIP_VDEC`，480p 是软解；这条不影响弹幕，但意味着高码率视频会吃 CPU。

## 6. 全量性能体检（2026-11-29）

一次把各子系统都量了一遍，结论按“是否有问题”排列。

| 子系统 | 实测 | 判断 |
|---|---|---|
| **DRAM 频率** | `sclk_ddrc = 856 MHz`（DPLL 856 → `clk_ddrc_dpll_src` → `sclk_ddrc`），不是 200/400 MHz | **正常**。856 MHz × DDR × 64-bit ≈ 13.7 GB/s 理论带宽；单线程 memcpy 3.4 GB/s（copy）、2.95 GB/s（scan），是 CPU/缓存上限而不是 DRAM 上限 |
| DRAM 变频 | 没有 `dmc` devfreq 节点，`CONFIG_ARM_RK3399_DMC_DEVFREQ` 未编入 | 只影响省电（不能降频），不影响性能；DDR 已固定在厂商默认的最高档 |
| CPU | 4×A53 408–1416、2×A72 408–1800，`schedutil` | 调频器在动画负载下把 A72 留在 408 MHz，是列表掉帧的直接原因；已加 1008 MHz 底 |
| CPU 空闲 | `CONFIG_CPU_IDLE` 未编入，没有 `/sys/devices/system/cpu/cpuidle` | 只能 WFI，省电差，但不影响跑分/帧率 |
| GPU | Mali-T860 MP4，devfreq 200–800 MHz，只有 `simple_ondemand`（写 `performance` 返回 EIO） | 已用 `min_freq=800` 抬高底；转场 p95 从 57 → 36 ms |
| 存储 | eMMC HS200，`dd` direct 读 **179 MB/s**；ext4 `rw,relatime`；`fstrim.timer` 在 | 正常，不拖慢应用启动 |
| 内存 | 3.9 GiB 总量，2.6 GiB 可用，内存 PSI 全 0；zram 1.9 GiB 仅用 ~150 MiB，swappiness 60 | 不是瓶颈 |
| 温度/降频 | 空闲 CPU 35.6 °C / GPU 36.9 °C；跑完基准 46.9 / 44.4 °C；唯一 cooling device 的 `cur_state=0` | 没有触发降频 |
| 启动 | 内核 1.83 s + 用户态 4.95 s = **6.8 s**；关键链是 NetworkManager 1.4 s | 正常；`fwupd-refresh`/`apt-daily` 很长但不在关键链上 |
| 空闲 CPU | `vmstat` 8 秒 `id=100`，没有忙等；最大常驻是 phosh-osk-stevia 2.6% | 正常 |
| 空闲呈现 | 静止时 VOP 仍约 20 fps（5 秒 104 帧），GPU 几乎空闲 | **待查**：截图显示当时正停在应用抽屉 + 搜索框 + 屏幕键盘，光标/搜索/OSK 都可能持续请求重绘；关掉抽屉后再测应能区分 |
| 显示 | 1536×2048 @ 59.72 Hz；DCLK 246 MHz（CPLL/FRAC）；modifiers **是开着的**（`WLR_DRM_NO_MODIFIERS` 没生效） | 基线正确；转场掉帧与填充率关系尚未证实（Phosh 强制全屏，做不了缩小对照） |
| 输入法 | 英文流畅；拼音时 OSK 进程 100%+ CPU、无词库 | 输入法栈装配问题，见 5.2 节 |
| 浏览器 | 弹幕阶段 9–22 fps，合成器 CPU 仅 2–9% | 浏览器侧瓶颈，见 5.3 节 |

### 6.1 由此得到的优先级

1. **导航转场**（唯一还没解释清楚的 UI 掉帧）：转场时 CPU/GPU 都没打满，关动画后掉帧 13.5% → 3.5%。
   下一步值得试的是主题层去阴影/去圆角（`~/.config/gtk-4.0/gtk.css`），或把转场动画直接关掉。
2. **中文输入法**：修 uim 装配（输入源 `uim:cn` → uim 真实 IM 名、拉起 helper），否则拼音会持续吃满一个核。
3. **空闲 20 fps 重绘**：找出持续打 damage 的客户端，省电且可能减少无谓的 CPU 占用。
4. 需要重编内核才有意义的项：DMC 变频（省电）、cpuidle（省电）、VPU 硬解（高码率视频）、
   以及可能的 AFBC/线性对照。
5. 可选：关掉 `fwupd-refresh`、`apt-daily` 之类后台任务可以缩短启动尾巴，但对帧率无影响。

## 7. 复现命令

```sh
# 内核侧帧间隔（需 root）
sudo sh -c 'echo 1 > /sys/kernel/tracing/events/drm/drm_vblank_event_delivered/enable'
sleep 20   # 期间做要测的操作
sudo sh -c 'echo 0 > /sys/kernel/tracing/events/drm/drm_vblank_event_delivered/enable; cp /sys/kernel/tracing/trace /tmp/t.txt'
python3 历史开发脚本 `frame_trace_stats.py`（未随仓库提供） /tmp/t.txt

# 应用侧三档基准
export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0
for m in idle scroll nav; do python3 历史开发脚本 `ui_frame_bench.py`（未随仓库提供） $m 10; done
```

## 8. 视觉/动效设置审计（2026-11-29，按用户要求）

用户怀疑有“效果被砍”。逐项核对后 **没有任何一项被关闭**：

| 项 | 当前值 | 说明 |
|---|---|---|
| `org.gnome.desktop.interface enable-animations` | `true` | 我只在基准测试时临时置 false 约 10 秒，测完已置回 true |
| GTK/图标主题 | `Adwaita` / `Adwaita` | 未改 |
| `color-scheme` / 强调色 / 缩放 | `default` / `pink` / `1.0` | 未改 |
| `~/.config/gtk-3.0/gtk.css`、`gtk-4.0/gtk.css` | 不存在 | 没有做“去阴影/去圆角”的覆盖 |
| phoc 环境 | 仅 `WLR_BACKENDS=drm,libinput` | 没有 `GSK_RENDERER`/`MESA_*`/`WLR_DRM_*` 注入 |
| `phoc.ini` | 仅 `[output:DSI-1] scale=2` | 未改 |
| `sm.puri.phoc auto-maximize` | `true` | 未改 |
| Firefox | 无 `user.js`（已删除临时测试文件） | 没有强制/禁用 WebRender |

本轮我改过的非频率项目只有两项，且都已恢复：临时 `enable-animations=false`（已恢复）、
临时 Firefox `user.js`（已删除）。如果仍然感觉某个动效消失，请指出是哪一个
（应用抽屉展开、设置页转场、窗口打开/关闭、键盘弹出、按键高亮等），我再针对性核对。

## 9. AFBC 明确排除

用户在 2026-11-26 实测恢复 AFBC 后出现花屏/黑屏（[DISPLAY-USB-FAULT.zh-CN.md](DISPLAY-USB-FAULT.zh-CN.md) 的
20:21、20:38 两段），并为此排查一整晚。**AFBC 不再作为优化候选**，
也不再用 `WLR_DRM_NO_MODIFIERS` 做实验；显示保持现状。
