# 变更日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### 新增
- 首次迁移时，空的摘要模板表会获得「会议纪要」「电话要点」「课程笔记」。模板不绑定模型，生成时使用当前默认摘要模型，也可在设置中单独指定。

### 迁移
- 启动时自动创建 `data_migrations` 表。模板表已有数据时全部保留，空表才写入上述模板。迁移标记与模板在同一事务中写入，之后即使删空模板也不会重新添加。

## [1.6.1] - 2026-12-06

### 修复
- `api.NewHandler` 的声纹仓库参数改为可选，兼容既有测试（CI 恢复绿）
- 重新生成 `web/project-site/public/api/swagger.json`

## [1.6.0] - 2026-12-06

### 新增
- **时间轴视图**：首页可在「列表 / 时间轴」之间切换，按天分组显示「今天 / 昨天 / 日期」，每组显示条数与总时长；选择存 `localStorage`（`scriberr-zh.view`）
- **全局声纹库**：`speaker_identities` 保存名字与声纹向量，`job_speaker_embeddings` 保存每条录音的说话人向量
- 分人时用 pyannote 输出的 speaker embedding 自动比对声纹库（默认阈值 0.72），命中即写入 `speaker_mappings`，同一个人以后自动认
- 重命名对话框新增「存入声纹库」勾选，命名即入库；接口 `GET/POST/DELETE /api/v1/transcription/identities*`
- 列表接口新增 `duration` 字段（取转录最后一段的 end），供时间轴统计

### 说明
- 旧任务没有声纹向量（本轮之前处理的），需要重新分人才会生成；新录音自动具备

## [1.5.0] - 2026-12-06

### 新增
- 自动逐轮分人：`internal/service/speakerize_daemon.go` 在主进程内拉起 `tools/speakerize.py --daemon`（模型常驻、串行、给转写让路、内存护栏）
- 转写完成后无需人工干预，`segments` 自动按说话人切分成逐句对话
- `speakerize.py`：新增 `--daemon` / `--poll` / `--min-available-mb` / `--max-duration` / `--retry-failed` / `--backfill-markers`
- 处理结果写入 `transcript.speakerize=true`，失败写 `speakerize_failed`，避免重复计算与死循环重试
- 脚本内自动设置 `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`，修复 torch≥2.6 加载 pyannote 权重的 UnpicklingError

### 变更
- 待处理任务改为**新任务优先**（`created_at DESC`），新录音不用排在历史积压后面

## [1.4.0] - 2026-12-05

### 新增
- 中文 i18n：`src/lib/i18n.tsx` 提供 `I18nProvider` / `useT()` / 字典，默认 `zh-CN`，可切换 `en`，选择存 `localStorage`（`scriberr-zh.locale`）
- 顶部新增语言切换（地球图标），日期格式随语言变化
- 已汉化：登录 / 注册 / 首页列表 / 详情页菜单 / 设置页标签 / 主题与播放器状态
- 品牌标识换成自有文字标（`中文` 徽标 + `scriberr-zh` 字标），不再使用上游 logo / 字形资源

### 说明
- 未汉化部分（设置页内部表单、对话框细节、后端返回的错误文案）保持英文，逐批迁移；提 PR 时优先补 `zh-CN` 与 `en` 两份 key

## [1.3.0] - 2026-12-05

本仓库首个版本：基于 Scriberr `a353078`（上游 main，2026-09-20），版本号接在上游 v1.2.0 之后。

### 新增
- 转写详情页**默认使用时间轴视图**（时间戳 + SPEAKER_xx），并在 localStorage 记住用户上次选择
- 中文快速开始文档 `docs/zh/QUICKSTART.md`
- 说话人分离说明文档 `docs/zh/SPEAKERS.md`
- `tools/speakerize.py`：把已有转写按词级说话人重新切段（可选后处理）
- 项目骨架：`CONTRIBUTING.md`、`ROADMAP.md`、`CODE_OF_CONDUCT.md`、issue/PR 模板、GitHub Actions CI

### 合入的上游社区 PR
- #500 上传进度 / 上传大小与速度 / 弹窗打开时忽略窗口拖拽（作者 [@Medallyon](https://github.com/Medallyon)）
- #501 音频流 401：刷新 auth cookie 后重试；注册时补发 access token cookie（作者 @Medallyon）
- #502 通过 `BASE_PATH` 支持子路径部署（作者 @Medallyon）
- #503 取消转写任务时杀掉整个进程组（作者 @Medallyon）
- #509 WhisperX 把 `initial_prompt` 传给转写命令（作者 [@jayhemnani9910](https://github.com/jayhemnani9910)）
- #510 Parakeet/Canary 的 pyannote 分离支持 `HF_TOKEN`（作者 @jayhemnani9910）

### 变更
- 品牌标识：页面标题、启动日志改为 `scriberr-zh`；compose 默认镜像改为 `ghcr.io/marlin-phone/scriberr-zh`
- 原 README 移至 `docs/upstream-readme.md` 作为历史参考

### 注意
- 本版本**不包含**数据库结构变更，可直接用旧数据卷升级
