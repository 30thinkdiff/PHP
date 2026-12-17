# 数据、播放和复核

运行版本及环境参见[主批次](cb20261217_01/P3/runtime.json)和[补充批次](cb20261217_02/version.json)。根目录为 AutoDL 数据盘 `/root/autodl-tmp/php`，包含 src、envs、student、runs、boundary。旧实验仍在 batches。Git 上的 CSV、图表可直接阅读。原始日志、场景与完整 MP4 留在 AutoDL。实际执行的研究分支为 `research/capability-boundary`。

## 查看真实记录

在有 SSH 访问权和 FFmpeg 的本机进入研究分支的仓库根目录，或使用工作区的 `~/robot-lab/outputs/php-autodl-38794/boundary.sh`。默认使用本次 AutoDL 地址，允许用 PHP_HOST 和 PHP_PORT 覆盖。实例关闭后无法在线播放。

```bash
bash reproduction/boundary/view.sh results
bash reproduction/boundary/view.sh video 125
bash reproduction/boundary/view.sh video 126
bash reproduction/boundary/view.sh video 127
```

|全局序号|记录|
|---|---|
|1、4|单低台、单高台|
|25、41|低低、低高|
|45、46|高低，低速侧过与高速完成|
|49、50|高高，低速超时与高速完成|
|125、126、127|同种子 201，全程低速、首障前加速、首障后加速|

124 轮主批次和 24 轮补充对照分别在 boundary/cb20261217_01 和 boundary/cb20261217_02。全局序号 125～148 对应后者 1～24。运行名可从 [all148.csv](final/all148.csv) 查到，视频位于 runs/运行名/physics.mp4。原始 10 个 MP4 的哈希在该表 video 列。第 127 轮补渲染的 SHA-256 为 `15d9c570fb5676faac681072c73e204b807f523a4317d8ddd65842896b70d605`，另存于该轮 posthoc_video.sha256。补渲染复用冻结的 scene.mjb、sim.jsonl 与 onnx_inputs.npz。

## 不重新仿真的独立核验

在有 AutoDL 访问权的本机研究仓库根目录执行。只读获取每轮统计、稀疏轨迹及三轮小型信号切片。无需下载完整视频、场景或模型。绘图端使用 Python 3.10、NumPy、Matplotlib 和 Noto Sans CJK 字体。分析脚本固定读取原始两个批次名，原始实验编号是审计协议的一部分。

```bash
set -eo pipefail
scripts="$PWD/reproduction/boundary/analysis"
work=$(mktemp -d)
cd "$work"
for id in 01 02; do
  ssh -T -p 38794 root@connect.nmb2.seetacloud.com \
    "cd /root/autodl-tmp/php && envs/hsmujoco/bin/python - $id" \
    < "$scripts/audit_episodes.py" > "$id.jsonl"
done
ssh -T -p 38794 root@connect.nmb2.seetacloud.com \
  'cd /root/autodl-tmp/php && envs/hsmujoco/bin/python -' \
  < "$scripts/extract_frames.py" > signals.npz
python3 "$scripts/summarize.py" figures
echo "$work/figures"
```

[全量表](final/all148.csv)的 o1 / o2 表示第一个、第二个障碍。entry 在近端前 0.65 m，center 在中心截面，exit 在远端后 0.1 m，support 为 exit 后首次足支撑并满足姿态条件的样本。contact_intervals 为各部位的首次、末次接触时间，区间内可能脱离。contact_samples 为去重后的接触样本数。pre 字段仅用于 BB，在 X=1.25 m 取样，next 为第二入口，lr 为深度图左、右三分之一区域的均值差。空白表示不存在、未到达或不适用。单台的 second=False 是代码占位，条件统计只对双台计算。深度均值为网络输入域，不是米。横向和航向正值朝左。时间从首条策略记录开始。

## 复跑到新目录

复跑需要另外的服务器时间。以下是复现入口，原批次已经完成。使用已搭好的专用环境、同一子模块、模型和数据盘，在独立空闲时段运行。研究报告、复核脚本和下列入口要使用已推送研究分支的完整版本。实验结束后将研究分支快进至交付版本。实际运行版本以每轮 meta 和 CSV 为准。

```bash
cd /root/autodl-tmp/php/src
source reproduction/env.sh
php_egl
git submodule status
"$W/envs/hsmujoco/bin/python" reproduction/boundary_test.py
main=cb$(date +%Y%m%d_%H%M%S)
bash reproduction/boundary.sh start "$main"
bash reproduction/boundary/repeat_timing.sh "$main" "${main}_02"
bash reproduction/boundary.sh watch
```

新运行默认从启动起计 3 小时。补充队列在主队列完成后检查同一截止时间，预算不足则不执行。复跑启动脚本会核对关键文件相对 ac94093 无差异，对独立驱动副本只替换新批次目录名和实际运行 SHA。不要在正在运行的工作树中切换分支。主批次的自适应规则可能选出不同组合，时间调度及种子不能保证逐帧再现。历史同步脚本的 SHA 和轮数针对原批次，不用于发布新实验。

本轮正式运行的最初命令、退出异常、无效尝试和人工恢复说明见[复现过程](../progress.md)。第 44 轮重跑前保留了源数据和 43 条备份。自动化系统遇到物理、进程或数值异常会停止。默认不重试，也不控制实例开关。
