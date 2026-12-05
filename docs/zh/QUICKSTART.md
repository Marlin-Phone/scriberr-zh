# 中文快速开始

## 1. 启动

镜像发布前用源码构建（推荐，能拿到最新修复）：

```bash
git clone https://github.com/Marlin-Phone/scriberr-zh.git
cd scriberr-zh
docker compose -f docker-compose.build.yml up -d --build
```

镜像发布后可以直接用：

```yaml
# docker-compose.yml
services:
  scriberr:
    image: ghcr.io/marlin-phone/scriberr-zh:latest
    container_name: scriberr
    ports: ["8340:8080"]
    volumes:
      - ./data:/app/data
      - ./whisper_models:/app/whisper_models
      - ./transcription_models:/app/transcription_models
    restart: unless-stopped
```

```bash
docker compose up -d
```

打开 `http://<主机IP>:8340`，**首次访问注册的管理员账号就是唯一账号**（单用户系统，没有找回密码功能，请记好）。

## 2. 第一次转写

1. 右上角头像 → 设置里确认语言为 `zh`（中文）
2. 首页拖入音频 / 视频文件，或点上传按钮
3. 选择转写配置（Profile），点 `Start Transcription`
4. 转写完成后点进条目，**默认就是时间轴视图**：左边时间戳、中间 `SPEAKER_00/01`、右边文字
5. 点 `⋮` 可以切换回纯文字视图、下载 SRT、打开摘要 / 对话

> whisper `small` 模型在 CPU 上大约 **2-4 分钟/条（1-3 分钟录音）**，第一次跑会先下载模型（几百 MB），国内网络建议提前配好代理。

## 3. 接上自己的 LLM（摘要 / 对话）

`Settings → AI / LLM`：

| 字段 | 值 |
|---|---|
| Provider | `openai`（兼容任何 OpenAI 协议的端点） |
| Base URL | 你的网关，例如 `http://127.0.0.1:3000/v1` |
| API Key | 对应令牌 |
| Model | 例如 `deepseek-chat` / `gpt-4o-mini` |

配好之后，详情页的 `AI Summary` 和 `Chat with Audio` 才会工作。**用本地/自建网关时注意**：Base URL 要能从容器内访问（`127.0.0.1` 指的是容器自己，宿主机要用 `host.docker.internal` 或局域网 IP）。

## 4. 目录说明

| 路径 | 内容 |
|---|---|
| `data/scriberr.db` | SQLite：用户、任务、转写文本、摘要 |
| `data/uploads/` | 上传的音频 |
| `whisper_models/` | Whisper 权重 |
| `transcription_models/` | whisperx / pyannote 等环境与权重 |

备份只需要备 `data/`（含数据库）+ 两个模型目录（可重新下载）。

## 5. 常见问题

**音频区显示 `Unable to load audio stream.`**
本版本已包含修复（刷新 cookie 后自动重试）。如果仍然出现：确认是**账号密码登录**而不是只用 API Key（`<audio>` 只能靠 cookie 鉴权）。

**转写很慢 / 内存不足**
CPU 转写 `small` 模型单任务约 1.5-2 GB。建议同时只跑 1-2 个任务，否则容易 OOM。

**容器重启后卡在启动（日志停在 Installing Parakeet dependencies）**
Scriberr 启动时会为 Parakeet / Sortformer 跑 `uv sync`，它会去拉 NVIDIA NeMo 和数 GB 的 CUDA 包，在代理/网络不稳时直接卡死，整个服务不监听端口。若你只用 WhisperX + pyannote，两个办法：

```yaml
environment:
  - UV_OFFLINE: "1"     # 让 uv 快速失败，跳过这两个适配器
```

并在 `whisperx_models` 对应目录放三个 >1MB 的占位 `.nemo` 文件，跳过模型下载：
`parakeet-tdt-0.6b-v3.nemo`、`diar_streaming_sortformer_4spk-v2.nemo`、`canary-1b-v2.nemo`。

**中文识别错字多**
这是 `whisper small` 的已知问题（CER 约 20%）。路线图里的 SenseVoice 适配会显著改善（约 8%）。

**说话人只有 30 秒一个标签**
见 [SPEAKERS.md](SPEAKERS.md)。
