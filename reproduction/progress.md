# PHP 复现日志（北京时间）

工作目录 /root/autodl-tmp/php，源码 src，环境 envs，权重 student，原始日志 logs，实验 runs。仅研究仿真。按 1.48 元/小时估算从首次核查起的墙钟时间，不代表账单。

## 2026-12-17 P0
- 15:36 登录。Ubuntu 22.04.1，cgroup 14 CPU / 60 GiB，RTX 3090 24576 MiB，驱动 580.105.08，nvcc 11.8，Miniconda Python 3.10.8。数据盘 50 GiB 空闲，系统盘已用 77 MiB。
- 私库起始无引用。本地 SSH 代理失败，改用本机 HTTPS 凭据推送，服务器不保存 GitHub 凭据。baseline/upstream 已远端核对为 c7c9ce3fc75a8754a7e403c58de3b6933254d01b（20 个提交）。未创建 main。Holosoma gitlink 4a0bf04cde5930af5ed59da797568d32be972525。递归下载超时，改用指定 SHA fetch 后接回子模块。
- 15:39 AutoDL TurboVNC 2.2.5 仅监听 127.0.0.1:5901，SSH 转发实测 RFB 003.008，xdpyinfo 1280×800。原生 GLX 缺失，VirtualGL 3.1.4 的 egl 后端已测 RTX 3090 OpenGL 4.6。
- 15:41 官方 python scripts/download_assets.py student --destination /root/autodl-tmp/php/student 通过。logs/model 为成功记录。另一路冗余 curl 超时，未使用其残缺归档。版本 [student-assets-v1](https://github.com/amazon-far/php_parkour/releases/tag/student-assets-v1)，归档和逐文件 SHA-256 见根目录 release-assets.json。
- depth_backbone.onnx 5b22466a218944e3b0ab0f4f82a910e3eec35375ee03e7fb94eb65fa88431b56
- student.onnx e426c4206181d511b838c76efc48e43636299b76cb5a15183977011589931628

- 15:45 Holosoma 补齐历史，git fsck --connectivity-only 通过，129 个可达提交。官方双环境用数据盘 Conda 前缀，Python 3.10.8，按项目 pyproject 安装 Unitree extras。未安装训练栈、Booster 或 Warp 仿真后端。复用镜像 Miniconda，设置进程级 HOME 和 CONDA_ENVS_PATH 让原始激活脚本找到环境。网络慢时改用华为 PyPI 镜像。无头 EGL 单球深度测试通过（独立探针环境，60×106）。
