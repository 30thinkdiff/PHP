# 吊架关闭后的残力与步态

旧流程只检查了吊架开关和脚部接触，漏掉实际外力。固定子模块 [VirtualGantry](https://github.com/amazon-far/holosoma/blob/4a0bf04cde5930af5ed59da797568d32be972525/src/holosoma/holosoma/simulator/shared/virtual_gantry.py#L337-L383) 的 Classic 分支假设每步自动清零，实测 MuJoCo 3.17.0 在此处持续保留 xfrc_applied。旧平地和默认场最长无接触区间用全身质心速度重建，垂直加速度约 −3.12 和 −3.13 m/s²。旧轮次没有逐帧外力记录，不能确证每轮残力大小。

当前包装器用 gantry_guard.py 在禁用瞬间清空吊架写入躯干的三个力分量。只适用于本次没有其他躯干施力源的单机器人场景。保留力矩、其他身体和后续所有物理步。没有改变策略、模型、PD、重力或子模块。仅检查 enabled=False 不足以验收。

## 同种子平地诊断

每项一次，非锁步仿真。数值见 [gantry.json](results/gantry.json)。最大无接触时间按 100 Hz 记录估算；质心加速度用最长无接触区间的内点计算。

|测量|原始 170121-ab_stock|清力 170222-ab_clear|
|---|---:|---:|
|关闭后竖直外力|224.48 N|0 N|
|最长无接触|0.59 s|0.12 s|
|无接触时质心竖直加速度|−3.13 m/s²|−9.84 m/s²|
|站立指令至停稳|12.33 s|1.22 s|
|期间水平净位移|12.34 m|1.36 m|
|2–8 s 无接触采样占比|47.17%|4.67%|
|2–8 s 基座倾角 P95|20.23°|25.69°|

33.59 kg 机器人约 68% 重量被抵消。原始对照还保留约 6.44 N 世界系 +X 外力。证据支持残力造成悬浮和长距离拖停。倾角并未同步降低，不将全部晃动归因于同一原因。旧结果保留为故障样本，不与新结果合并。

## 默认场复查

170319-ab_course 的外力记录全零。前两处通过。第三处 76 cm 障碍出现双手、膝、踝接触，录像中机器人爬到台上并在末段下台。原统计脚本因攀爬俯身在 18.04 s 触发基座倾斜阈值，输出 fell_before，不能单凭该字段判摔倒。末段没有完整 1 s 落地确认窗口，保留原标记，未计为通过。尚无全程成功结论。

## 重复诊断

在 AutoDL 源码目录执行。旧单障碍矩阵未重跑。平地和默认场文件保留在 /root/autodl-tmp/php/runs，日期前缀 20261217-。

```bash
source reproduction/env.sh
php_egl
PHP_GANTRY=stock TAG=ab_stock DURATION=26 bash reproduction/run.sh
PHP_GANTRY=clear TAG=ab_clear DURATION=26 bash reproduction/run.sh
TAG=ab_course TERRAIN=default DURATION=25 COMMANDS='[[0,0,"stand"],[2,0,"forward"]]' bash reproduction/run.sh
"$W/envs/hsmujoco/bin/python" reproduction/audit_gantry.py "$W"/runs/*-ab_*
```

本机执行 bash reproduction/watch.sh stock、flat、course，分别观看未清力、清力、清力后的默认地形。视频开头含约 2 秒吊架下放。
