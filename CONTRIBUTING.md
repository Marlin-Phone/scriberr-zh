# 贡献指南

谢谢你愿意花时间。这个仓库是从一个停更项目分出来的**下游**，我们的第一原则是：**不重复造轮子，也不和上游抢方向**。

## 先看这三条

1. **通用 bug 修复优先回提上游**。如果这个 bug 在上游也存在、且与中文无关，请先给 [上游](https://github.com/rishikanthc/Scriberr) 提 PR；上游不响应时再提到这里，并在 PR 里注明。
2. **中文/本地化相关改动放在本仓库**。ASR 后端、中文摘要模板、说话人逐轮切分、中文文档，这些是我们要做的事。
3. **一次 PR 一件事**。修 401 和改 README 不要放一起，review 成本会翻倍。

## 开发环境

| 组件 | 版本 | 说明 |
|---|---|---|
| Go | 1.24+ | `go.mod` 为准 |
| Node.js | 22+ | 前端 |
| Python + uv | 3.12 / 最新 | 模型环境由程序自动创建，本地调试时才需要 |

```bash
git clone https://github.com/Marlin-Phone/scriberr-zh.git
cd scriberr-zh
make dev      # 后端热重载 + 前端 vite
make test     # Go 单元测试
```

前端：

```bash
cd web/frontend
npm ci
npm run dev       # 本地开发
npm run build     # 生产构建（CI 会跑）
npx eslint .      # lint
```

## 提交前自检

- [ ] `go build ./...` 通过
- [ ] `go test ./...` 通过（如果不能跑模型环境，至少跑与本次改动相关的包）
- [ ] `cd web/frontend && npm run build` 通过（改了前端时）
- [ ] 没有提交 `.env`、密钥、真实录音、个人数据
- [ ] 新增的中文文案没有把 `Scriberr` 写成官方名义

## 提交信息

用 Conventional Commits 前缀，方便生成变更日志：

```
feat(zh): 中文摘要模板
fix(api): 音频流 401
docs: 补充说话人说明
chore: 升级依赖
```

中文正文可以，第一行尽量控制在 72 字符内。

## PR 要求

- 描述里写清：**现象 / 原因 / 怎么验证**
- 涉及 UI 的改动请附截图（前后对比）
- 涉及数据库结构变更的，必须同时更新 `CHANGELOG.md` 并说明迁移方式
- 如果是从上游 PR 搬过来的代码，**保留原作者署名**，并在描述里链回原 PR

## 报告问题

用 issue 模板。请附：

- 版本 / 镜像 tag / 部署方式（docker compose / 二进制）
- 操作系统与架构
- 相关日志（**先脱敏**：去掉路径里的用户名、IP、文件名里的手机号）
- 复现步骤

## 行为准则

见 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。简单说：对事不对人，技术争论可以有，人身攻击不行。

## 许可

提交 PR 即表示你同意以 MIT 许可发布你的贡献。
