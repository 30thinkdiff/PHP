# PHP 复现日志（北京时间）

**请以[修复后 48 轮报告](README.md)为准。** 17:01 前的历史成绩受吊架残力影响，不能用来评价学生策略。见[校正记录](gantry.md)。

工作目录 /root/autodl-tmp/php，源码 src，环境 envs，权重 student，原始日志 logs，实验 runs。仅研究仿真。按 1.48 元/小时估算从首次核查起的墙钟时间，不代表账单。

## 2026-12-17 P0
- 15:36 登录。Ubuntu 22.04.1，cgroup 14 CPU / 60 GiB，RTX 3090 24576 MiB，驱动 580.105.08，nvcc 11.8，Miniconda Python 3.10.8。数据盘 50 GiB 空闲，系统盘已用 77 MiB。
- 私库起始无引用。本地 SSH 代理失败，改用本机 HTTPS 凭据推送，服务器不保存 GitHub 凭据。baseline/upstream 已远端核对为 c7c9ce3fc75a8754a7e403c58de3b6933254d01b（20 个提交）。未创建 main。Holosoma gitlink 4a0bf04cde5930af5ed59da797568d32be972525。递归下载超时，改用指定 SHA fetch 后接回子模块。
- 15:39 AutoDL TurboVNC 2.2.5 仅监听 127.0.0.1:5901，SSH 转发实测 RFB 003.008，xdpyinfo 1280×800。原生 GLX 缺失，VirtualGL 3.1.4 的 egl 后端已测 RTX 3090 OpenGL 4.6。
- 15:41 官方 python scripts/download_assets.py student --destination /root/autodl-tmp/php/student 通过。logs/model 为成功记录。另一路冗余 curl 超时，未使用其残缺归档。版本 [student-assets-v1](https://github.com/amazon-far/php_parkour/releases/tag/student-assets-v1)，归档和逐文件 SHA-256 见根目录 release-assets.json。
- depth_backbone.onnx 5b22466a218944e3b0ab0f4f82a910e3eec35375ee03e7fb94eb65fa88431b56
- student.onnx e426c4206181d511b838c76efc48e43636299b76cb5a15183977011589931628

- 15:45 Holosoma 补齐历史，git fsck --connectivity-only 通过，129 个可达提交。官方双环境用数据盘 Conda 前缀，Python 3.10.8，按项目 pyproject 安装 Unitree extras。未安装训练栈、Booster 或 Warp 仿真后端。复用镜像 Miniconda，设置进程级 HOME 和 CONDA_ENVS_PATH 让原始激活脚本找到环境。网络慢时改用华为 PyPI 镜像。无头 EGL 单球深度测试通过（独立探针环境，60×106）。

## P1 模型接口
- 15:47 source reproduction/env.sh 后执行 "$W/envs/hsinference/bin/python" reproduction/probe.py。首次测量见 interface.json，包括按顺序列出的 29 个关节、默认角、实际配置 Kp/Kd、缩放、全部输出形状与两路首输出。固定输入预热 10 次后各 100 次，ORT 1.23.2 CPUExecutionProvider，视觉 p50/p95 0.360/0.466 ms，学生 0.194/0.233 ms，进程峰值 RSS 97356 KiB。固定输入不作策略表现证据。
- 官方 run_php_sim.sh 选 G1 半球手、Classic 500 Hz、机身 D435i。depth_shm_plugin.py 以 10 Hz 异步渲染 60×106，替换无效值，裁去顶部 2 行及左右各 4 列，限制 0.3–3 m，双三次抗锯齿缩放 58×87。再限制上界，低于 0.15 m 视为空洞设为 3 m，(d-0.3)/2.7-0.5，约 ±0.5，下侧允许插值过冲。深度共享内存 depth_img_shm 为 float32 [1,1,58,87]。
- run_php_inference.sh 使用 lo 上的 Unitree 接口，50 Hz。depth_distillation.py 取最新帧 depth_image [1,58,87]，即使 depth_obs 队列容量为 3，导出模型仅吃一帧。编码得 32 维向量。actor_obs 历史长度 1，按顺序拼接上次裁剪动作 29（起始零）、基座角速度 3、相对默认关节角 29、关节速度 29、躯干坐标系重力 3。再拼 15 维独热指令和视觉向量得到 obs [1,140]，另传全零 time_step [1,1]。仅 actions 驱动机器人，其他六项输出不参与控制。
- 站立 0，低速的前、左45、左90、右45、右90 对应 1–5，高速对应 6–10，后退均为 11。12–14 未用。切换模式后重新发方向。模型与机器人关节名顺序一致，动作裁剪到 ±100，保留模型序作为下一次反馈，按机器人序乘逐关节缩放（本次均 1）再加默认角和偏移。配置 PD 增益优先于 ONNX 元数据。初始化 stiff hold 另用启动姿态与增益。

## P0 / GUI 验收通过
- 15:51 安装结束，16:10 恢复会话后复查 logs/deps。uv pip check 两侧分别 221、76 项兼容。仿真 MuJoCo 3.17.0、Torch 2.6.0+cpu，推理 pin 4.1.0、far-unitree-sdk 0.1.6。版本约束取自实机 freeze，未在第二台机器重装。
- 16:25 VirtualGL 单测通过仍不足以证明 GLFW 可用。初次 GUI 失败原因是直接启动 Xvnc 时缺少 -dridir。试过 3.2.1 和 libxfont2，最终保留 AutoDL 推荐 2.2.5，显式传 Mesa DRI 路径。DISPLAY=:4，127.0.0.1:5904，SSH 15904 实测 RFB 003.008。VirtualGL EGL 显示 RTX 3090，官方窗口 853×533，10 Hz 深度线程和物理循环正常。证据 logs/vnc4、windows、gui4。未安装桌面，未改驱动。

## P2 平地闭环通过，有停车延迟
- 原命令追加平地 preset 导致 Tyro 重复子命令错误，见 logs/firstsim。run_php_sim.sh 仅将硬编码 terrain 改为 PHP_TERRAIN 环境变量，未设置时仍走官方默认。
- runs/20261217-161156-plane 下放 0.8 m 未接地退出。161307-ground 下放 1.1 m 接地，默认 ORT 线程下 11 s 仅 221 步，仿真平均 241.7 Hz。改为每个 CPU session 单线程。161423-flat 552 步，499.8 Hz，站立指令后 3 s 仍向前。161535-stop 低速后 6 s 仍移动，161653-longstop 延长等待后停稳。162315-shortstep 仅前进 1 s 后同样有长滑行。全保留。
- 16:25 正式 runs/20261217-162428-fullflat，52bb8f648883b808a41efa2c123a6f12e955dc7a。DURATION=26 TAG=fullflat bash reproduction/episode.sh。吊架接地后释放，站立→前进→左45→前进→高速→站立，1302 次，499.9 Hz。末秒水平速度中位 0.008 m/s。方向指令有效，但未证明跟踪精度。停车过程位移很大，不满足即时制动。每轮启动全新进程和历史，初始站立多轮复现。仿真侧 100 Hz 记录 qpos、qvel、ctrl、接触，策略侧 50 Hz 记录 DDS 状态、动作、目标。真实世界坐标取自 MuJoCo，Unitree 状态接口将位置和线速度填零。
- 同一提交开始保存实际 ONNX 输入并逐帧检查独热编码及上一次动作。自动化中相机线程退出时自行释放 EGL；消费端关闭但不删除生产者的共享内存。未修改 Holosoma、ONNX、PD、物理或推理频率。视频从同一轮 scene.mjb 与实测 qpos 离线渲染，含释放前 2 s，非参考动作。

## P3 早期官方地形执行记录（评分已撤回）
- runs/20261217-162538-course，52bb8f6，默认 OBJ，2 s 后低速前进至 25 s。前两块 0.38 m 障碍在 t=7.97、11.36 s 检测到越障后低位接地，两处均记录右踝接触。第三处 0.76 m 偏出，末端横向偏移 4.83 m。未证明爬上高台。
- runs/20261217-162757-fastcourse，41847ec，同场景 2 s 后高速前进至 18 s。首障中心横向偏移 1.20 m，未接触。两轮观察时长不同，均未覆盖全部障碍。没有向策略指定路线或终点。两轮命令持续前进，无规划器。10 Hz 视觉输入分别变化 250 和 180 次，不据此宣称视觉因果贡献。
- metrics.py 分析 100 Hz 物理状态，按世界系障碍凸包中心截面、远边后 0.25 m、落地及 1 s 稳定判定。站停首次满足连续 1 s 内至少 95% 采样水平速度低于 0.1 m/s。fullflat 测得延迟 14.86 s、位移 14.96 m。自定探索指标与论文评测分开。全量明细见 results/。

## P4 自动化与 GUI 通过
- 16:35 在 :4 用 X11 事件实测官方窗口 11 次 8、9 和策略终端 ]、w、松键。logs/gui-test-sim 与 logs/gui-policy-20261217-163931.log。初测强制关闭 xterm 留下推理进程，163621-standcheck 被互斥保护挡住。终止该测试进程后重跑。GUI CPU 包装器增加随 Viewer 退出功能。16:39 重测后无遗留推理或仿真进程。远端程序和 SSH 握手已测，未在人手操作的桌面 VNC 客户端做验收。
- 16:37 TAG=standcheck DURATION=10 COMMANDS='[[0,0,"stand"]]' bash reproduction/run.sh，90a4fe0，新进程重置历史，501 步，末秒速度中位 0.0023 m/s，最低骨盆 0.7858 m，自动输出 MP4，302 帧。正式输入回放每轮抽 50 帧，核对 latent、动作、目标及动作历史，见 results/checks.json。采集格式与 GUI 用法见 README.md。

## P5 早期小样本探索（评分已撤回）
- 16:30–16:34，99de9b3，种子 42，sweep.py 顺序运行 8 个条件，全部留档，旧计数 6/8 已撤回。末端结果、启动状态和资源见 results/，逐帧证据在 runs/。单障碍为人工构造的独立封闭网格，非原论文数据集。
- 对相同几何比较延迟起动。实际起步点 x 从 -0.071 m 变到 -0.050 m，vx 从 +0.006 到 -0.002 m/s，均通过。这只覆盖自然站立变化。58 cm 接触后未过中心，76 cm 一次手撑通过；不宜推出高度阈值。
- 16:38 用更严格的足部接触地面判据替换任何接触，离线重算默认场和全部单障碍，状态与通行时间未变。16:39 GUI 二次启动实测松键恢复指令 0，窗口进程退出后无策略残留。

## 补充场景与交接
- P0 环境验收 fb9c566，P1 接口 38dc292，P2 平地 41847ec，P3 评估 4cdb6d7，P4 自动化 7e63116，P5 对照 fa0476a。逐次 push 后均核对 feature/reproduction 远端 SHA。未合并 main。脚本从 P0 到 P2 并行调试，先推了已验证的模型接口，环境验收在 GUI 打通后单独推送。
- AutoDL 直接下载动作匹配数据超时，本机将官方 HTTPS 归档经 SSH 直接流入远端 cache/assets-db.tgz。SHA-256 df645d933fff5415714d26748537c6662713db580ee0746f1c4141931d4d09c5。临时清单仅替换 URL 为 file URI，官方脚本按原摘要解压，再用仓库原始清单 --verify 通过。未将数据库写入 Git。
- 164524-slope 的列表参数解析失败，改用 Tyro 列表字面量。164620-slope 成功运行但越界。164813-climb_58、164847-climb_76 均触碰后偏离，164922-yaw10 通过。详见 README.md。17 个 MP4 均在数据盘。默认场经 SSH 管道 ffprobe 验证 H.264，960×540，677 帧，27.08 s。16:50:48 GPU 0 MiB，作业已结束。实例仍开机。

## 17:01–17:05 吊架诊断
同一 seed 42、26 s 指令、两份官方 ONNX，0ce9ef8 对照测试。原始模式下关闭吊架后仍有约 224 N 上拉，清力后没有。已更正旧结论。新 sim.jsonl 在第八列追加躯干所受外加力与扭矩，接触仍为第七列。首批三轮 meta 的命令与 GPU 行之间换行错误，精确命令见 gantry.md，输出格式已修正。三轮数值检查通过，脚本默认清力且验收逐帧检查。修复后只重跑了平地和默认场，GUI 清力适配及原单障碍矩阵尚未复验。17:04:55 GPU 0 MiB。

## 2026-12-17 修复后批次 b20261217_211714（北京时间）

- 48 轮，24 个条件 × 种子 42、43。先验收平地与标准障碍，再独立运行其余 46 轮。前两轮计入总数。物理、模型、通信、时间、视频核验失败会中止。正式实验中未通过障碍、偏离等属于任务结果，照常记录。review_tilt 需人工看视频区分俯身与跌倒。站立末态不等于整轮成功。
- 17:38 的初测中，38 cm 轮偏离中心，且策略退出段错误。17:43 再试，释放通信接口时仍报退出码 139。保留两个旧批次，不将其混入正式批次，也不能将新批次第一次越障通过当成可重复成功率。清理顺序改为等仿真端完全结束后再销毁策略侧通信对象。尚未取得原生堆栈，根因未确证。
- 21:13 平地物理与策略均正常退出，FFmpeg 在后台终端读输入时挂起。独立重新解码 702 帧，校验视频 SHA、实际 ONNX 重放及物理记录后复用，原 SHA 342aec505e4284f643d3ac91982aadb9a58d7b37。停车 1.21 s，仿真 500.00 Hz，策略 50.00 Hz。第二轮及后续使用 08824c0f3d83cd3315609ee0195069688501deaa，禁用后台标准输入。38 cm 轮 9.12 s 达到通行条件，351 帧，仿真 500.00 Hz，策略 49.99 Hz。两轮残力均为零，首段水平漂移约 2.2 cm。21:17:55 自动进入第 3 轮。此处仅为启动快照。
- AutoDL 的 /root/autodl-tmp/php/batches/b20261217_211714 含 plan.json、实时 progress.txt、status.json、每轮 completed.jsonl、累计 results.csv 和 report.md。计划在 batches/latest，汇总随每轮完成更新，原始记录在 runs/各轮目录。ETA 采用最近最多 8 轮扣除设定时长后的开销中位数。运行中勿切换服务器代码或手动启动仿真。单个后台阶段限 70 分钟，余盘低于 5 GiB 不启动下一轮，结束不自动关机。
- 在本机 /home/hhd/robot-lab/outputs/php-autodl-38794 执行 ./progress.sh 查看一次、./progress.sh watch 每 10 秒刷新、./progress.sh results 查看结果、./progress.sh video 2 播放第 2 轮、./progress.sh pause 请求下一轮前暂停。退出 watch 不影响远端。SSH 已登录时也可直接 cat /root/autodl-tmp/php/batches/latest/progress.txt。主动暂停后，确认无异常，在 /root/autodl-tmp/php/src 执行 bash reproduction/background.sh resume。遇 ERROR 先查 error.txt、单轮日志和进程状态，不盲目重跑。

## 第 43 轮进程异常与恢复

2026-12-17 21:49:03，批次 b20261217_211714 在 42/48 停机保护。首次第 43 轮 yawp10，seed 43，初始 yaw +10°，38 cm 单箱。仿真已写入 sim_closed，策略日志在 closing policy transport 后报 SIGSEGV，Python 栈指向 08824c0 的 reproduction/hooks.py 第 179 行，正在清空 unitree_interface。该版本 pybind 对象没有公开 close 方法。等待仿真端退出仍无法完全避免此问题，未取得 C++ 栈确认内部原因。

- 保留 runs/20261217-214829-b20261217_211714_43_yawp10_432963 和批次下 incident_43_432963。事后仅运行 metrics.py、verify.py。有效记录 12.0169 秒，601 步，轨迹判定 pass，50 个样本的 ONNX 重放最大绝对差为零。该进程退出码为 139，不计入 48 轮。
- bba2215 仅在独立的批量仿真策略子进程内持有原生句柄，等深度采集停止、仿真退出、官方入口正常返回、记录落盘后调用 os._exit(0)，由操作系统回收进程资源，跳过 Python 的退出回调及原生析构。父进程须同时确认返回标记及零退出码，才写 policy_closed。无异常捕获放行。该处理限定于一次一进程的 Sim2Sim，不用于真机或进程内连续重置。
- 保存原计划、异常信息与已验收记录，仅变更计划的运行 SHA。21:53:17 在 src 用下列命令继续，第 43 轮同一配置重跑 9.056 秒越障，策略 50.0023 Hz，仿真 500.0063 Hz，释放后残力 0 N，视频 352 帧，正常退出。全部执行结果按每行实际 SHA 追溯。
- 现场启动命令为 `screen -dmS php48 bash -c 'bash reproduction/background.sh worker resume; echo exit=$?; sleep 4'`。旧版直接启动 screen 偶发没有 worker 日志就退出。c752305 让父 shell 保持终端，并检查会话和新增日志，使用隔离的模拟 worker 验证，未额外启动机器人实验。新批次从 src 执行 `bash reproduction/background.sh start`，暂停后用 `bash reproduction/background.sh resume`，错误时先核实原因及代码版本。已有批次完成后无需再次启动。

## 48 轮验收记录

正式批次含 24 种条件，各用种子 42、43。第 1 轮使用 342aec5，第 2～42 轮使用 08824c0，第 43～48 轮使用 bba2215。相同配置的物理结果仍可能受实时调度差异影响。前 42 行与停机时的备份逐字节一致。48 个视频的 SHA-256 均与生成时一致，合计 20976 帧。每轮独立重放 50 个采样点，合计 2400 个，最大绝对差 0，使用 CPUExecutionProvider。批次硬件检查、通信、推理、渲染和记录均完成。

| 场景 | 轮数 | 自动判据 |
|---|---:|---|
| 平地 | 10 | {'stable_end': 10} |
| 单障碍 | 34 | {'pass': 21, 'review_tilt': 5, 'off_line': 8} |
| 官方连续地形 | 4 | {'review_tilt': 2, 'off_line': 2} |

- 仿真频率 498.94～502.88 Hz，策略 49.85～50.01 Hz。各轮推理 P95 的中位数 4.41 ms。起步前水平漂移最大 4.91 cm，释放后最大残力 0.0 N。
- 单轮采样峰值的最大值为 GPU 221 MiB、进程树 RSS 1358 MiB。各轮 CPU 核心占用中位数的中位数 1.32 核。资源监测覆盖闭环阶段，每约 0.5 秒采样，不含后处理视频的峰值。
- 有效轮次累计耗时约 36.3 分钟，按 1.48 元/小时折算约 0.89 元。此值不含异常、排查、环境准备和实例等待，实际按平台账单。完整记录见 [逐轮指标](results/b20261217_211714/results.csv)、[实验计划](results/b20261217_211714/plan.json) 与 [逐轮复核](results/b20261217_211714/audit.json)。
- 平地 stable_end 只说明末态。单障碍和连续地形采用原有 metrics.py 判据。off_line 代表在障碍中心横截面越界。review_tilt 需要回看实际运动。该算法会将一次倾斜后的其他障碍标为 fell_before，在攀爬时可能过于保守。连续场景的 32 秒窗口未要求规定时间内完成 12 个障碍，不能推导出完整路线成功率。
- 38 cm 单箱初始偏航 +10°、+20° 合计通过 4/4，−10°、−20° 合计偏离 4/4。样本很少，后续可配对检查进场横向位移、实际航向、脚接触相位和相机视野。不能据此判断策略存在固定左右偏差。
- 在数据盘 src 目录执行 `../envs/hsmujoco/bin/python ../batches/b20261217_211714/audit_batch.py ../batches/b20261217_211714` 可重新审计。脚本也随结果分支提供。原始文件及视频均留在数据盘。

## 2026-12-17 六轮偏离复核

[俯视轨迹与实际深度帧](results/b20261217_211714/lateral.png) 来自 sim.jsonl、policy.jsonl、scene.mjb 和 onnx_inputs.npz，未重跑。偏移以 +X 前进、+Y 左为准，取骨盆首次到达障碍中心 X 截面的位置。off_line 仅表示该位置在障碍二维凸包外。review_tilt 汇总 fall、fell_before 和 unstable，常规触发为骨盆高度不足 0.4 m 或局部竖轴与世界竖轴点积小于 0.25，连续 25 个 100 Hz 样本。落地后 100 个样本内任一异常也会触发 unstable。整轮取清单中首个未通过障碍的状态。这些是本项目评价规则，未修改官方模型或原有统计。

- 第 17 轮在 2.008～2.568 秒收到左前指令，随后前进。中心截面 Y 为 +1.905 m。第 20、22 轮初始偏航为 −10°、−20°，均持续前进，Y 为 −2.131、−3.638 m。三轮均未记录箱体接触。
- 第 31 轮第一个台阶记录左脚踝、左膝和右脚踝接触。仅凭接触列表无法判断第一步是否踩空。9.02 秒通过，第 2 个台阶在 10 秒深度图右侧可见，机器人从左侧经过，Y 为 +2.208 m。
- 第 32 轮快速前进，前 3 个障碍通过。第 3 个高台通过前约 15.69 秒 Y 已为 −0.60 m。第 4 个障碍可见于 16.8～17.3 秒深度图左侧，随后第 4～6 个障碍处 Y 为 −1.478、−3.147、−4.918 m。
- 第 48 轮障碍接近过程中向右偏，8.291～8.302 秒有左手接触记录。中心截面 Y 为 −1.011 m，该截面边界约 ±0.37 m。
- 深度中可见、模型是否利用、是否存在主动绕行意图是三个不同问题。这里没有把下一个障碍的中心或路径误差编码为目标。后续评估可分别统计到达、对准、接触、翻越、落地和再对准，单独标记安全侧向通过。
