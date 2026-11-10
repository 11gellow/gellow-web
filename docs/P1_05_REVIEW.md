# P1-05 保留功能收尾（2026-11-10）

F已提交8413ef9，两边完整199 passed，开发者代码已采用。Codex集中处理工程检查，不为构建与兼容性核对制造额外手写练习。

| 保留能力 | 本轮证据 |
| --- | --- |
| scores读写 | 新后端完整199回归中含真实旧接口JSON/状态对照、提交回滚 |
| 已发布文章详情/首页设置 | 同一回归含发布过滤、旧JSON/缓存、设置键不解析 |
| 旧公开附件 | 原bytes/文件名/MIME/Range及预览下载对照 |
| 主页/CSS/JS/图标 | 真实旧应用字节对照、API边界、未知路径真实404 |
| 旧文章链接桥 | 新scripts/test-legacy-post-redirect.mjs执行实际BlogPost.vue脚本，模拟框架/browser边界；known/trim/NFC/missing/empty共5种通过 |
| Blog与像素风/播放器/小游戏源码 | 生产页面未改；npm run build成功；test-shuffle、test-quote-shuffle、test-outline-levels通过 |
| 已有上传隔离 | test-sec01-upload.mjs共7通过；未恢复旧管理或上传入口 |

首次构建未能启动是dev缺少node_modules。按已有package-lock执行npm ci --no-audit --no-fund后构建成功，锁文件未改，未批准额外安装脚本。依赖安装报告的弃用提示不在本轮更新依赖。

现存缺口：test-note-output仍失败，8 !== 3，与Phase 0 Q-01一致，未通过删文章修测试；构建仍提示3个图片相对路径和大bundle，沿Q-02保留。未做浏览器交互/视觉回归，不能把脚本替身测试称为真实浏览器测试；线上/云DB/Cookie/同源切换继续留P1-06/P1-07或已有延期项。未推送、合并main、部署或操作生产库。

原管理写入/上传接口按SEC-01隔离决策不恢复；后续认证阶段才设计受保护版本。P1-05本地迁移与保留兼容范围验收完成，不等于生产切换完成。用户检查通过后继续授权下，下一项进入P1-06-A：本地SQLite显式初始化第一切片（积分表），其余迁移/部署另列。
