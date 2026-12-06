<h1 align="center">scriberr-zh</h1>
<p align="center"><b>Scriberr 的中文增强下游 · 本地自托管的音频转写与说话人分离</b></p>
<p align="center">[English](docs/en/README.md) | 简体中文</p>

> **衍生声明**
> 本项目基于 [rishikanthc/Scriberr](https://github.com/rishikanthc/Scriberr)（MIT 许可）。
> 与原项目作者**没有隶属关系，也未经其背书**，不代表官方维护或官方立场。
> 上游自 2026-09 起没有新的代码提交，本仓库合并了它积压未合并的社区 PR，并在此基础上维护中文使用场景。
> 上游恢复开发后，我们优先同步其改动，并把通用修复回提给上游。

---

## 为什么有这个仓库

原项目本身很好用，但停在了「能用」而不是「中文用户好用」：

1. **中文识别率**：上游默认的 `whisper small` 中文 CER 约 20%，专有名词经常错；中文场景需要更强的后端（SenseVoice / Paraformer 等）。
2. **说话人只到 30 秒粗粒度**：whisperx 把 whisper 的 30 秒长段整体挂一个 speaker（重叠最多者投票），27 秒里 6 个来回也只显示一个人。词级的说话人其实已经存在 `word_segments` 里，只差按它重新切段。
3. **摘要模板是英文的**：LLM 配置好之后默认没有中文模板，会议纪要 / 电话要点 / 课堂笔记都要自己写。

这三件事我们都在做，并把过程公开在这里：**踩过的坑就是别人要踩的坑**。

## 与上游的差异

| 方面 | 上游 Scriberr | scriberr-zh（本仓库） |
|---|---|---|
| 音频播放 401 修复 | 未合并（[#501](https://github.com/rishikanthc/Scriberr/pull/501)） | ✅ 已合入 |
| 注册后 cookie 缺失导致音频 401 | 未合并 | ✅ 已合入 |
| 取消任务只杀父进程 | 未合并（[#503](https://github.com/rishikanthc/Scriberr/pull/503)） | ✅ 已合入（整组 kill） |
| 子路径部署 `BASE_PATH` | 未合并（[#502](https://github.com/rishikanthc/Scriberr/pull/502)） | ✅ 已合入 |
| 上传进度 / 大小 / 速度 | 未合并（[#500](https://github.com/rishikanthc/Scriberr/pull/500)） | ✅ 已合入 |
| WhisperX `initial_prompt` | 未合并（[#509](https://github.com/rishikanthc/Scriberr/pull/509)） | ✅ 已合入 |
| Parakeet/Canary 的 `HF_TOKEN` | 未合并（[#510](https://github.com/rishikanthc/Scriberr/pull/510)） | ✅ 已合入 |
| 转写默认视图 | 词流视图（不显示说话人） | **默认时间轴视图**（时间戳 + SPEAKER_xx），并记住上次选择 |
| 界面语言 | 仅英文 | **中文（默认）+ 英文**，右上角地球图标切换 |
| 品牌标识 | 上游 logo | 自有文字标，不使用上游 logo / 域名 |
| 说话人逐轮切分 | 无 | 🚧 `tools/speakerize.py`（在路线图上） |
| 中文摘要模板 | 无 | 🚧 路线图 |
| 中文 ASR 后端 | whisper only | 🚧 路线图 |

## 时间轴与声纹库

- **时间轴**：音频库右上角可切换「列表 / 时间轴」，按天分组并统计条数与总时长。
- **声纹库**：在详情页给某个说话人命名时勾选「存入声纹库」，之后所有录音会自动认出这个人（余弦相似度 ≥ `SPEAKER_MATCH_THRESHOLD`，默认 0.72）。
  - `GET /api/v1/transcription/identities` 列出已入库的人
  - `POST /api/v1/transcription/identities/enroll` 用某条录音的说话人入库
  - `DELETE /api/v1/transcription/identities/{id}` 删除

## 自动逐轮分人（本项目增强）

上游 whisperx 的分人是「按 30 秒左右的整段贴一个 speaker」，一段里换人看不出来。
本项目把 `tools/speakerize.py` 作为**常驻后处理**集成进主进程：

- 转写完成（`status=completed`）后自动跑，用词级时间戳把每个词归属到人，再按人切句；
- 模型只加载一次，串行处理，新任务优先（`created_at DESC`）；
- 有转写任务在跑时自动让路，内存不足时等待，避免和 whisperx 抢内存；
- 处理成功写入 `transcript.speakerize=true`，失败写入 `speakerize_failed=<原因>`，不会死循环重试。

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `SPEAKERIZE_AUTO` | `true` | 关闭常驻后处理设为 `false` |
| `SPEAKERIZE_PYTHON` | 镜像内 pyannote venv | 解释器路径 |
| `SPEAKERIZE_SCRIPT` | `/app/tools/speakerize.py` | 脚本路径 |
| `SPEAKERIZE_MODEL` | `pyannote/speaker-diarization-3.1` | 分人模型 |
| `SPEAKERIZE_POLL` | `20` | 轮询间隔（秒） |
| `SPEAKERIZE_MIN_AVAILABLE_MB` | `3000` | 内存护栏 |
| `SPEAKERIZE_MAX_DURATION` | `0` | 单条时长上限（秒，0=不限） |

手册命令（容器内）：

```bash
python tools/speakerize.py --job <id> --write      # 单条
python tools/speakerize.py --backfill-markers      # 给已逐轮的旧任务补标记
python tools/speakerize.py --retry-failed          # 清除失败标记以重试
```

## 界面

| 登录 | 列表 | 详情（默认时间轴视图） |
|---|---|---|
| ![](docs/screenshots/login-zh.png) | ![](docs/screenshots/dashboard-zh.png) | ![](docs/screenshots/detail-zh.png) |

右上角地球图标切换 中文 / English。

## 快速开始（Docker Compose）

```yaml
services:
  scriberr:
    image: ghcr.io/marlin-phone/scriberr-zh:latest
    container_name: scriberr
    ports:
      - "8340:8080"
    volumes:
      - ./data:/app/data
      - ./whisper_models:/app/whisper_models
      - ./transcription_models:/app/transcription_models
    restart: unless-stopped
```

```bash
docker compose up -d
# 打开 http://localhost:8340 ，首次访问注册管理员账号
```

> 镜像正在准备中：在镜像发布前，可以直接用仓库自带的 `docker-compose.build.yml` 从源码构建：
> `docker compose -f docker-compose.build.yml up -d --build`

细化的中文说明见 **[docs/zh/QUICKSTART.md](docs/zh/QUICKSTART.md)**。

## 本地开发

| 组件 | 版本 |
|---|---|
| Go | 1.24+（见 `go.mod`） |
| Node.js | 22+ |
| Python | 3.12 + [uv](https://github.com/astral-sh/uv)（模型环境由程序自己装） |

```bash
make dev          # 后端 air 热重载 + 前端 vite
make test         # Go 测试
make build        # 产出内嵌前端的单二进制
```

前端单独构建：

```bash
cd web/frontend && npm ci && npm run build
```

## 子路径部署

```bash
BASE_PATH=/scribe docker compose up -d
```

## 文档

- [中文快速开始](docs/zh/QUICKSTART.md)
- [说话人分离：为什么只有 30 秒一个标签，怎么补](docs/zh/SPEAKERS.md)
- [路线图](ROADMAP.md) · [变更日志](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md)
- 上游原始文档（安装方式仍适用，镜像名需自行替换）：[docs/upstream-readme.md](docs/upstream-readme.md)

## 致谢

- [@rishikanthc](https://github.com/rishikanthc)：原作者，写了一个真正好用的本地转写工具
- [@Medallyon](https://github.com/Medallyon)：#500 #501 #502 #503 的作者
- [@jayhemnani9910](https://github.com/jayhemnani9910)：#509 #510 的作者
- 所有在上游提过 issue / PR 的人

## 许可证

MIT，见 [LICENSE](LICENSE)。衍生说明与版权归属见 [NOTICE](NOTICE)。
