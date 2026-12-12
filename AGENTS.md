# Gellow Web 开发入口

2026-12-13 最新进度　教学暂停，直接在 dev 按整个 Phase 开发和验收，子任务之间不停下确认。Phase 1 本地验收完成，下一阶段为 Phase 2 注册与本地认证。详见 dev 的 docs/PHASE1_ACCEPTANCE.md。线上切换另行授权。

两份用户规范是长期依据，必须同时遵守：[总规划](docs/specs/DEVELOPMENT.md)、[学习与双分支规范](docs/specs/LEARNING_WORKFLOW.md)。它们是用户于 2026-11-04 提供的原文；新指令优先，冲突须记录，不静默改写历史。

- 恢复上下文先读 [STATUS](docs/STATUS.md)、[TASKS](docs/TASKS.md)，再核对 Git 状态与当前目录所属分支。
- 按需读 [PROJECT](docs/PROJECT.md)、[ARCHITECTURE](docs/ARCHITECTURE.md)、[DECISIONS](docs/DECISIONS.md)；实际业务任务设计前按学习规范阅读六份管理文档（含 [LEARNING](docs/LEARNING.md)）。
- Phase 0 已完成，SEC-01 本地实现已提交到 dev（62f24eb）。2026-11-04 用户调整优先级：以原计划 Phase 1 工程化为主线，P1-01 已完成本地开发与教学验收（记录见 dev/learn 的 docs/P1_01.md），P1-02本地验收已完成并获提交确认，跨平台检查按用户要求延期；P1-03本地已提交4cb8487，Turso隔离验证单列待办；P1-04已在dev提交32e8949；P1-05-A已在dev提交1b61e35（提示后实现、64测试）；P1-05-B已在dev提交63298e0（修正后104测试）；P1-05-C已在dev提交f06ce61（119测试）；P1-05-D已在dev提交cefb7af（修正后142测试）；P1-05-E已在dev提交a27aff3（176测试）；P1-05-F已提交8413ef9（199测试），本地保留功能收尾917c527；P1-06-A已提交d788378（修正后216测试）；2026-12-13暂停P1-06-B，保留练习，当前先看learn工作区docs/RESTART_SCORES.md与docs/TEACHING.md的回归计划，明确恢复后再继续CLI；SEC-02、SEC-03 和 SEC-01-RELEASE 延期，不阻塞本地开发。仍遵守双分支教学流程，一次一个小任务；计划调整不自动启动功能或授权部署。
- main 稳定；dev 完整参考实现；learn 教学。实际路径、同步、恢复和验收见 [WORKFLOW](docs/WORKFLOW.md)。不得在 main 开发业务，不整体合并 learn 到 dev。
- 教学按后续[节奏补充规范](docs/TEACHING.md)：一轮安排一组相关编码工作，简单时可约2～3个函数，再按能力扩大逻辑与跨文件范围，数量不作硬指标。工程检查由Codex集中处理；完整练习包与Review集中汇报。dev答案不提前展示，按需Hint 1～4，不主动填完TODO；正确的开发者实现优先整合。
- 正式功能提交必须经过练习、Review、复盘、选择性整合、最终测试、文档同步和开发者完成确认。此前不创建最终功能 Commit。不得自动 Push、部署或合并 main。
- 不覆盖用户未提交内容；未提交代码不受 Git 提交保护，跨工作区复制前检查双方并创建可恢复快照。禁止强制 reset、clean 或覆盖式 checkout；不修改线上数据库。
- 不凭过时 README 删除代码。保留像素风、文章、播放器、小游戏；旧代码用途和调用方审查见 [PHASE0](docs/PHASE0_REVIEW.md)。
- 私有正文和附件不得进入公开 Git 或静态产物；公开 NOTE 分类并不等于私有。故意错误仅限隔离 learn，不植入认证或权限漏洞。
- 完成任务同步 TASKS、STATUS、必要的 LEARNING 和决策。未执行的验证明确写未执行；重要选型记录理由、替代方案、代价与确认依据。重大需求/架构改变未经授权先确认。

- 按用户2026-11-04新要求减少碎片问答：将检查、验证、Review/复盘与说明集中汇报；保留实际练习输入与最终提交确认，不逐项反复询问。

- 按用户最新基础说明：仅学过Python，语法与手写需巩固；Flask、HTTP/网络、接口、数据库未系统学习。每轮编码前先详细讲解本轮知识、对象/方法与调用链，给可边读边写的材料，再布置成组练习；规则见TEACHING，当前讲义在dev/learn的docs/P1_03_PRIMER.md。
