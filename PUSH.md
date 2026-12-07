# 推送到 GitHub（通道恢复后执行）

本地仓库已初始化并提交（commit `9e18f72`，20 个文件，工作区干净）。交稿环境代理对 github.com 的 CONNECT 隧道稳定返回 502，推送未能执行；gitee 同期可达，判断为 GitHub 专属通道问题，非凭据或仓库问题。

代理恢复后，在本目录依次执行：

```bash
# 1. 在 GitHub 网页新建公开仓库 temed-course-distill-skill（不要勾选初始化 README/LICENSE，本地已有）
#    地址：https://github.com/new

# 2. 绑定远端并推送（凭据由本机 git credential helper 提供，无需在命令里写 token）
git remote add origin https://github.com/jiangyange/temed-course-distill-skill.git
git branch -M main
git push -u origin main
```

推送后核对：仓库文件应为 20 个，首个提交为 `9e18f72`，README 为作品集主文档。无需再做任何改动。

凭据说明：本机 git credential helper 已存 GitHub 凭据，推送会自动读取；本文件与仓库任何文件都不含 token。
