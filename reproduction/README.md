# PHP 公开学生策略复现报告

**2026-12-18 新实验**　[冻结学生策略的 148 轮能力边界报告](boundary/final/REPORT.md)包含单台参考、双台组合、切档筛选与独立配对验证。本页其余部分保留早期 48 轮的评价口径。

## 48 轮实验说明了什么

**公开学生策略在正面接近低障碍时表现稳定，也展示了连续翻越和高台攀爬能力。** 第 32 轮中，机器人连续通过 38 cm、38 cm 和 76 cm 三个障碍，随后从第四个障碍右侧经过。这个案例说明，完成一次攀爬和在落地后对准下一处障碍，需要分别评估。

本报告采用 2026-12-17 修复吊架残力后的批次 `b20261217_211714`。24 种条件各运行两次，种子为 42、43。48 轮均完成闭环与数据校验。每个条件仅有两次观测，第一轮平地和第一轮标准箱还承担启动验收，结果只描述这一批次。

[逐轮结果](https://github.com/30thinkdiff/PHP/blob/results/b20261217_211714/reproduction/results/b20261217_211714/report.md) · [实验计划](https://github.com/30thinkdiff/PHP/blob/results/b20261217_211714/reproduction/results/b20261217_211714/plan.json) · [指标 CSV](https://github.com/30thinkdiff/PHP/blob/results/b20261217_211714/reproduction/results/b20261217_211714/results.csv) · [障碍与视频校验记录](https://github.com/30thinkdiff/PHP/blob/results/b20261217_211714/reproduction/results/b20261217_211714/audit.json) · [六轮轨迹和深度帧](https://github.com/30thinkdiff/PHP/blob/results/b20261217_211714/reproduction/results/b20261217_211714/lateral.png)

### 机器人接到了什么指令

38 轮障碍实验里，36 轮先站立再持续前进，2 轮先向左前方运动约 0.55 秒再前进。**没有一轮向策略指定必须翻越的障碍、目标中心、必经路线或终点。** 深度图与本体状态实时反馈给策略，方向和速度档位按预设时序发送。障碍位置只用于场景布置及事后评分，脚本没有根据路径偏差自动纠偏。

[部署策略](https://github.com/amazon-far/holosoma/blob/4a0bf04cde5930af5ed59da797568d32be972525/src/holosoma_inference/holosoma_inference/policies/depth_distillation.py#L47-L61)用 15 维独热向量编码方向和速度档位。站立、低速前进、高速前进的索引分别为 0、1、6。[交互式运动匹配程序](../motion_matching/motion_matching/run.py#L54-L58)中的 0.8 和 2.2 m/s 是该程序的参考速度。Sim2Sim 学生策略接收离散指令，实际速度随步态、地形和接触变化。

| 平地前进档位 | 轮次 | 种子 42 平均水平速率 | 种子 43 平均水平速率 |
|---|---|---:|---:|
| LOW | 4、28 | 0.731 m/s | 0.731 m/s |
| HIGH | 6、30 | 2.137 m/s | 2.133 m/s |

四轮都在约第 2 秒开始前进。以首条策略记录为零点，取第 3 秒至第 5 秒之前的 `sim.jsonl` 样本，逐帧计算骨盆水平速率 `sqrt(vx² + vy²)` 再求均值。该窗口包含横向运动，不代表沿目标路线的推进速度。

### 如何解读翻越结果

| 场景 | 轮数 | 实际观测 |
|---|---:|---|
| 平地 | 10 | 10 轮末段稳定，未据此判断整段步态质量 |
| 单障碍 | 34 | 21 轮满足翻越判据，8 轮从侧方经过，5 轮姿态待复核 |
| 官方连续地形 | 4 | 从起点分别连续通过 2、2、1、3 个障碍，按第 7、8、31、32 轮排列 |

**21/34（61.8%）是单障碍样本中满足几何与落地判据的比例。** 它保留了侧向经过和待复核的全部样本。由于没有标注每一轮是否实际尝试翻越，也没有设定导航终点，这个比例无法衡量尝试翻越后的成功概率或自主到达率。

- 在自建单箱场景中，初始偏航为零且起步后只给前进指令的 20 cm 箱有 2/2 轮通过，38 cm 箱有 14/14 轮通过。后者合并了不同距离、速度档位和启动时间。这个子集用于说明正面接近条件下的表现，不能外推到任意来向。
- 同样筛选条件下，自建及原始资产的 58 cm、76 cm 单障碍共 8 轮，5 轮姿态待复核，3 轮侧向经过。第 32 轮在连续场景通过 76 cm 高台，提供了攀爬能力的实例。现有样本尚不足以确定高障碍的可靠性。
- 第 31 轮通过第一处台阶后从第二处左侧经过，第 32 轮通过第三处高台后从第四处右侧经过。后续障碍在记录的深度帧中可见。仅凭这些观测，无法确定机器人是否主动选择绕行，也无法归因于视觉失效。

[评分代码](metrics.py)检查骨盆通过中心截面时的位置、越过远边后的足部着地与姿态稳定性。`off_line` 表示首次到达障碍中心 X 截面时骨盆位于其横向边界外，仍可能有肢体接触。`review_tilt` 表示高度或倾角触发复核，攀爬俯身也可能触发。[批次汇总](batch.py)取首个未通过障碍的标签。32 秒观测窗内未到达的后续障碍不能逐个计为翻越失败。

> **历史数据说明**　17:01 前的实验受[吊架残力](gantry.md)影响，旧版 6/8、停车距离及偏航结论已撤回。下文旧记录仅供故障追溯。当前 run.sh 和 gui.sh 默认显式清力，直接调用上游 run_php_sim.sh 不含修复。

[复现日志](progress.md) · [关节顺序、增益、姿态与实测 ONNX 输出](interface.json)

## 实验范围与依据

[论文](https://arxiv.org/pdf/2602.15827)通过运动匹配构建技能链，训练跟踪教师，再通过蒸馏与强化学习获得视觉学生。[训练指南](../wbt_training/README.md)还覆盖教师、DAgger、PPO 与导出。本轮按[部署指南](../wbt_training/DEPLOY.md)和[固定 Holosoma 指南](https://github.com/amazon-far/holosoma/blob/4a0bf04cde5930af5ed59da797568d32be972525/src/holosoma_inference/docs/workflows/sim-to-sim-depth-locomotion.md)使用公开 D435i 示例学生，未训练、未改权重或控制算法。实验口径不对应论文的整套技能与成功率表。持续的方向由脚本给定，步态、手脚支撑和身体运动由学生输出与物理引擎共同产生。没有世界坐标导航、路点追踪或外部动作回放。

## 在现有 AutoDL 运行

```bash
ssh -p 38794 root@connect.nmb2.seetacloud.com
cd /root/autodl-tmp/php/src
source reproduction/env.sh
"$W/envs/hsinference/bin/python" reproduction/probe.py
DURATION=26 TAG=fullflat bash reproduction/run.sh
TERRAIN=default TAG=course DURATION=25 COMMANDS='[[0,0,"stand"],[2,0,"forward"]]' bash reproduction/run.sh
TERRAIN=default TAG=fastcourse DURATION=18 COMMANDS='[[0,0,"stand"],[2,1,"forward"]]' bash reproduction/run.sh
```

每行单独运行。run.sh 依次启动仿真、策略、分析、数值核验与视频编码。每轮新进程重建状态、历史与共享内存，默认 SEED=42，LOWER=1.1。COMMANDS 的三项为释放后策略时间秒、模式 0 或 1、方向名（stand / forward / back / left_45 / right_45 / left_90 / right_90）。TERRAIN 可为 plane、default 或绝对 OBJ 路径。POSE 为可选的 x y z qx qy qz qw，空格分隔。不要同时开两个仿真实例，官方脚本会重建同名共享内存。

新机器复建时沿用本镜像的 /root/miniconda3、Ubuntu 22.04、NVIDIA EGL。已安装的实例无需重复以下步骤。

```bash
mkdir -p /root/autodl-tmp/php && cd /root/autodl-tmp/php
git clone -b feature/reproduction --recurse-submodules https://github.com/30thinkdiff/PHP.git src
cd src
git remote add upstream https://github.com/amazon-far/php_parkour.git
git branch baseline/upstream c7c9ce3fc75a8754a7e403c58de3b6933254d01b
bash reproduction/setup.sh
bash reproduction/vnc.sh install
```

私库需要读权限。原实例由官方源克隆后通过本机 HTTPS 认证转推，Git 凭据不写入实例。环境脚本只在当前 shell 改 HOME，重新登录即可恢复。hsmujoco.txt、hsinference.txt 来自本轮实机环境，Torch CPU 轮子单独安装。新机安装流程尚未在另一实例复验。

## 在 VNC 中操作 Viewer

以 [AutoDL GUI 指南](https://www.autodl.com/docs/gui/)为基础，将 TurboVNC 与 VirtualGL 解包至数据盘，使用 -localhost、Xauthority、VNC 密码和 SSH 转发。无完整桌面。只在本机执行第一行建立隧道，第二行在另一个本机终端私下查看独立 VNC 密码，不要提交密码。

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:15904:127.0.0.1:5904 -p 38794 root@connect.nmb2.seetacloud.com
ssh -p 38794 root@connect.nmb2.seetacloud.com 'cat /root/autodl-tmp/php/cache/secret'
```

在远端 src 目录执行 `bash reproduction/gui.sh sim`，另一终端在深度创建后执行 `bash reproduction/gui.sh policy`。TurboVNC Viewer 连 `127.0.0.1::15904`。默认平地，用 `PHP_TERRAIN=terrain-load-step bash reproduction/gui.sh sim` 切换官方场。鼠标移至 Viewer，按 8 逐步下放至接地，本次约 11 次，9 释放。移至旁边的策略终端按 ] 启动，w/s 前后、a/d 左右 45°、q/e 左右 90°，= 切速后重新给方向，松键或 z 请求站立。o 为阻尼，可能倒地，i 恢复刚性姿态。Backspace 重置仿真，完全重置历史需重启双进程。关闭时用 Ctrl+C 结束两个终端；Viewer 退出时 GUI 包装器也通知策略退出。gui_check.py 仅用于空闲专用测试显示器，会注入按键。

## 旧数据归档与评价方法（受残力影响）

| 运行目录（均在 /root/autodl-tmp/php/runs） | 结果 | 策略 Hz | 含预处理的推理 p50 / p95 ms | 采样显存 MiB |
|---|---|---:|---:|---:|
| 20261217-162428-fullflat | 26 s，最终稳定 | 50.00 | 3.92 / 4.26 | 215 |
| 20261217-162538-course | 低速 25 s，通过前两块，第三块偏离 | 50.00 | 3.77 / 4.12 | 130 |
| 20261217-162757-fastcourse | 高速 18 s，首障偏离 | 50.00 | 3.72 / 4.20 | 130 |

每轮 physics.mp4 使用 25 fps 仿真时间，后处理渲染现场记录的 MuJoCo 模型和物理状态。无需复制视频到本地，有 SSH 和 ffplay 时可在本机运行 `bash reproduction/watch.sh flat`，另可用 course、stock 或完整目录名，flat 和 course 已指向清力后的录像。本地未保存整段视频。

- meta 记录开始、代码版本、模型 SHA、命令和结束。原始环境及日志均位于该轮目录。sim.jsonl 每行依次为单调时钟、仿真时间、吊架状态、qpos、qvel、ctrl、接触几何对及距离；geoms.json 记录几何对应的身体。policy.jsonl 为时钟、相对秒、指令、推理毫秒、深度最小/最大/均值、接收状态、裁剪后的网络动作与最终目标。onnx_inputs.npz 保存实际输入。视频不是 Viewer 屏幕录制。
- 物理与推理独立以墙钟调度，相同种子仍有时序差异。100 Hz 状态日志可能漏掉短接触。resources 每约 0.5 s 采样，RSS 按进程相加可能重复计共享页，GPU 是整卡采样峰值，CPU 是相邻有效采样估计的核数中位数。单线程 ORT、记录及断言都计入闭环延时。不是硬实时保证。
- 单障碍要求骨盆通过障碍中心截面内，超过远边 0.25 m 后脚接地、骨盆低于 1.12 m、基座竖轴投影大于 0.7，随后 1 s 未出现基座离地小于 0.4 m 或竖轴投影小于 0.25。通行时刻从策略启动到满足落地条件。此规则允许手、膝接触，不能证明动作自然或冲击合理。旧版离线评分按依次翻越全部障碍检查覆盖情况。该条件未输入策略。
- 默认场低速两次右踝接触并在 7.97、11.36 s 达到通过条件，第三块偏离。高速首障横向偏移 1.20 m，未接触。平地 10 s 独立纯站立检查末秒速度 0.0023 m/s。行进中切站立比原地保持难得多。停止定义为首次有 1 s 内至少 95% 的水平速度采样低于 0.1 m/s。

## 历史单障碍探索（作废）

在 src 执行 `source reproduction/env.sh; php_egl; "$W/envs/hsmujoco/bin/python" reproduction/sweep.py`。可在末尾追加单个名称。标准场为 1×1.5 m 封闭箱体，中心 x=5 m，高 0.38 m，站立 2 s 后低速前行 10 s。以下 8 项一次性执行，种子 42，每项仅一个样本。

| 名称 | 条件 | 通行结果 |
|---|---|---|
| base | 标准 | 7.60 s |
| low | 高 0.20 m | 8.73 s |
| mid | 高 0.58 m | 触碰后未到中心截面 |
| high | 高 0.76 m | 9.98 s，双手、髋、踝接触 |
| near | 中心距 3.50 m | 7.22 s |
| fast | 高速 | 6.60 s |
| left | 先左 45° 持续 0.55 s，再向前 | 偏离，中心处 y=0.852 m |
| late | 多站立 1 s 后前行 | 9.23 s |

旧版 6/8 已撤回。8 轮监测窗口共约 241 s，不含离线编码。仿真约 500 Hz，策略 49.57–50.00 Hz，单轮峰值 RSS 1328–1347 MiB，CPU 中位 1.27–1.33 核，显存峰值 130–265 MiB。保留全部失败，不能从单次 58 cm 失败与 76 cm 成功推断高度趋势。

## 历史资产和初态测试（作废）

- Holosoma 自带 terrain_slope.obj 沿 +Y 方向布置。以 (0,−3,0.8) 和初始偏航 90° 起步，2 s 前行，6 s 站立。第 5.08–5.83 s 检出斜面接触，6.67–6.83 s 检出平台接触，末端 y=7.76 m 超出地面边界 7.42 m。未安全停止。没有套用沿 X 的箱体验收。
- [官方动作匹配资产](https://github.com/amazon-far/php_parkour/releases/tag/motion-matching-assets-v1)中的 climb_58、climb_76 原始 box.obj 无地板。用 assets.py 仅平移 XY 中心至 (5,0)，补单独地板；Z 和朝向不变。两轮均偏离中心截面，y 分别 −0.610、−1.178 m，前者有左膝接触，后者有左髋和左手接触。原始障碍形状的测试与论文完整场景有区别。这也限制了宽箱成功案例可支持的结论。
- 独立复测同一自建标准场，将初始偏航从 0° 改为 10°。起步时实测偏航约 −2.2° 与 16.0°，两轮均通过，中心处 y 从 −0.339 变为 +0.389 m。不能单凭这对样本将差异归因于偏航。平地完整序列发左转指令前后基座偏航约 −0.5°、51.4°，实测响应不等于精确跟踪。
- 原资产、坡道、偏航单独列示，均不计入前述 6/8。

复跑补充场景前，用 sweep.py base 生成一次标准场。

```bash
cd /root/autodl-tmp/php/src
source reproduction/env.sh
php_egl
TERRAIN="$H/src/holosoma/holosoma/data/motions/g1_29dof/whole_body_tracking/terrain_slope.obj" POSE='0 -3 0.8 0 0 0.70710678 0.70710678' DURATION=9 TAG=slope COMMANDS='[[0,0,"stand"],[2,0,"forward"],[6,0,"stand"]]' bash reproduction/run.sh
if test -d "$W/databases"; then
  python scripts/download_assets.py databases --destination "$W/databases" --verify
else
  python scripts/download_assets.py databases --destination "$W/databases"
fi
"$W/envs/hsmujoco/bin/python" reproduction/assets.py
export COMMANDS='[[0,0,"stand"],[2,0,"forward"]]' DURATION=12
for name in climb_58 climb_76; do
  TERRAIN="$W/runs/meshes/$name.obj" TAG=$name bash reproduction/run.sh
done
TERRAIN="$W/runs/meshes/h0.38_x5.obj" TAG=yaw10 POSE='0 0 0.8 0 0 0.08715574 0.99619470' bash reproduction/run.sh
```

## 实验边界与下一步

建议保持官方学生权重和底层控制不变，将其作为后续研究的运动执行器。将两类任务分开设计与统计。

1. **指定翻越**。明确给出必经障碍，分别记录接近对准、尝试翻越、越过后落地和落地后重新对准。侧方经过记为未完成指定翻越，单列实际尝试情况。
2. **目标通行**。给出终点、允许通行的区域和安全约束。在满足约束并到达终点时，翻越与侧向通行均可计为成功。比较到达率、时间、路径长度及失稳情况。

在相同初态下比较持续前进与闭环纠偏，检验利用接近姿态、速度和接触状态预测落地位置及下一障碍对准误差，能否改善连续通行。以上为研究建议，本次未开展训练、视觉消融、泛化检验或真机验证。

### 早期环境搭建及旧轮次成本（不含修复后批次）

从 15:36:07 首次核查至 16:50:48 收尾检查约 74.7 分钟，按 1.48 元/小时折算 1.84 元，含额度中断。未计首次核查前和此后的实例运行时间，实际以 AutoDL 账单为准。数据盘使用约 13 GiB，runs 约 1.8 GiB，系统盘已用约 1 GiB。当时未发现仿真、训练或队列残留，VNC 仅监听本机回环地址。
