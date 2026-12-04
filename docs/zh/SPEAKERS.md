# 说话人分离：为什么只有 30 秒一个标签

## 现象

打开一条双人通话的转写，时间轴视图里每 30 秒才换一次 `SPEAKER_00 / SPEAKER_01`；明明中间来回说了 6 轮，界面却全挂在一个人身上。

## 原因

Scriberr 的 whisperx 适配器分两步：

1. **WhisperX** 用 whisper 把音频切成 30 秒左右的段，输出文字 + **词级时间戳**（`word_segments`）
2. **pyannote** 输出说话人时间轴（谁在 0-3 秒说话、谁在 3-18 秒说话）

合并时用的是 **「重叠最多者投票」**：对每个 30 秒段，统计哪个说话人重叠时间最长，就把整个段标成那个人。所以段内换人会被抹平。

词级的说话人信息其实**已经存在**，只是没有按它重新切段。

## 临时解法（当前）

```bash
docker cp tools/speakerize.py scriberr:/app/speakerize.py
docker exec -e SCRIBERR_DB=/app/data/scriberr.db scriberr   python /app/speakerize.py --job <job_id 前 8 位> --write
```

做的事：

1. 读任务的音频路径与转写 JSON
2. 跑 pyannote（2 人）得到时间轴
3. 让**每个词**继承说话人（±1.5 秒平滑，抵消电话串音造成的边界抖动）
4. 按说话人变化切开原段，合并相邻同人短段（<0.6 秒缝隙、<2.5 秒且 <10 字的碎片并入上一段）
5. `--write` 写回数据库（先备份原 JSON 到 `data/temp/speakerized/`），界面立即生效

```bash
# 批量（跳过已分过的）
python /app/speakerize.py --all --write
# 只跑一部分，避免和转写队列抢 CPU
python /app/speakerize.py --all --shard 0/2 --write
# 回滚某一条
python /app/speakerize.py --revert --job <job_id>
```

⚠️ 注意事项：

- **一次只跑一个 pyannote 进程**。两个并发各约 2.3 GB，很容易把 3 GB 限额的容器打爆
- 带分离比纯转写慢一个数量级（99 秒录音约 10-16 分钟）
- 分出来只有 `SPEAKER_00/01`，**不会认人**；姓名称呼在界面 `Rename Speakers` 里手动绑（存 `speaker_mappings` 表）

## 下一步（v0.2.0）

把这段逻辑接进转写完成后的后处理，做成开关：

```yaml
environment:
  - SPEAKERIZE_MODE=auto      # off | auto | manual
  - SPEAKERIZE_MIN_SPEAKERS=2
  - SPEAKERIZE_MAX_SPEAKERS=2
```

如果你有更好的切分策略（例如基于 VAD + 说话人变化点检测），欢迎提 PR —— 这是路线图里最需要外部输入的一项。
