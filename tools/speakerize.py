#!/usr/bin/env python3
"""speakerize.py — 给已有转写补说话人，并把 segment 按人切开。

为什么需要：Scriberr 的 whisperx 只把 whisper 的 30 秒长段挂一个 speaker
（mergeDiarizationWithTranscription 用"重叠最多者"投票），所以 27 秒的段里
即使有 6 个轮次，界面也只显示一个人。词级 speaker 其实已经存进
word_segments，只是没有按它重新切 segment。

本脚本：
  1. 读 job 的 audio_path + transcript JSON
  2. 跑 pyannote 分人（2 人）
  3. 让每个词继承说话人（±1.5s 平滑，抵消电话串音导致的边界抖动）
  4. 按 speaker 变化把原 segment 切开，合并相邻同人短段
  5. --write 时写回 DB（先备份原 JSON），界面即可显示对话

注意：脚本直接读写 Scriberr 的 SQLite 与上传目录，请先停掉转写队列或确认没有并发写入，
并在 --write 前保留数据库备份（脚本会为每个 job 存一份原始 JSON 到 BACKUP）。

用法（在 scriberr 容器内，或能访问同一个 DB 的环境里）：
  python speakerize.py --job 1bdeb57c --write
  python speakerize.py --all --limit 5 --write
  python speakerize.py --revert --job 1bdeb57c
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
from collections import Counter

DB = os.environ.get("SCRIBERR_DB", "/app/data/scriberr.db")
BACKUP = os.environ.get("SCRIBERR_SPEAKERIZE_BACKUP", "/app/data/temp/speakerized")
AUDIO_ROOT = os.environ.get("SCRIBERR_AUDIO_ROOT", "/app/data/uploads")

PAD = 1.5          # 词两侧的平滑窗口（秒）
MERGE_GAP = 0.6    # 相邻同人段合并阈值（秒）
MIN_RUN_SEC = 2.5   # 短于此时长
MIN_RUN_CHARS = 10  # 且短于这么多字，视为边界抖动，并入上一段


def open_db():
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def load_job(conn, job_id):
    cur = conn.execute(
        "SELECT id, title, audio_path, transcript, diarize FROM transcription_jobs WHERE id LIKE ?",
        (job_id[:8] + "%",),
    )
    row = cur.fetchone()
    if not row:
        raise SystemExit(f"没有找到 job {job_id}")
    return {
        "id": row[0],
        "title": row[1] or "",
        "audio_path": row[2],
        "transcript": json.loads(row[3]) if row[3] else None,
        "diarize": row[4],
    }


def audio_path_of(job):
    p = job["audio_path"] or ""
    if p.startswith("/app/data/"):
        return p
    name = os.path.basename(p)
    return os.path.join(AUDIO_ROOT, name)


_PIPE = {}


def diarize(path, model_name, warm=True):
    """模型只加载一次：from_pretrained 要 90+ 秒，逐文件加载会把批量拖死。"""
    import torch
    from pyannote.audio import Pipeline

    if model_name not in _PIPE:
        torch.set_num_threads(int(os.environ.get("TORCH_THREADS", "4")))
        _PIPE[model_name] = Pipeline.from_pretrained(model_name)
    pipe = _PIPE[model_name]
    out = pipe(path, min_speakers=2, max_speakers=2)
    ann = getattr(out, "speaker_diarization", out)
    return [(s.start, s.end, lab) for s, _, lab in ann.itertracks(yield_label=True)]


def overlap(a, b, c, d):
    return max(0.0, min(b, d) - max(a, c))


def assign(words, turns, pad=PAD):
    """每个词取窗口内覆盖时长最大的说话人。窗口比词长，用来压掉边界抖动。"""
    out = []
    for w in words:
        s, e = float(w["start"]), float(w["end"])
        score = {}
        for ts, te, lab in turns:
            score[lab] = score.get(lab, 0.0) + overlap(s - pad, e + pad, ts, te)
        lab = max(score, key=score.get) if score else None
        out.append((s, e, lab, w.get("word", "")))
    return out


def rebuild_segments(words_with_spk):
    """按说话人把词序列切成轮次。"""
    runs = []
    for s, e, lab, txt in words_with_spk:
        if runs and runs[-1]["speaker"] == lab and s - runs[-1]["end"] < 1.0:
            runs[-1]["end"] = e
            runs[-1]["text"] += txt
        else:
            runs.append({"start": s, "end": e, "text": txt, "speaker": lab})

    merged = []
    for r in runs:
        short = (r["end"] - r["start"]) < MIN_RUN_SEC and len(r["text"].strip()) < MIN_RUN_CHARS
        if merged and (short or merged[-1]["speaker"] == r["speaker"]) and r["start"] - merged[-1]["end"] < MERGE_GAP:
            merged[-1]["text"] += r["text"]
            merged[-1]["end"] = r["end"]
        else:
            merged.append(dict(r))

    for r in merged:
        r["text"] = r["text"].strip()
        r["start"] = round(r["start"], 3)
        r["end"] = round(r["end"], 3)
    return [r for r in merged if r["text"]]


def speakerize(job, model_name):
    tr = job["transcript"]
    if not tr:
        return None, "没有转写文本"
    words = tr.get("word_segments") or []
    if not words:
        return None, "没有词级时间戳，无法按人切分"

    turns = diarize(audio_path_of(job), model_name)
    if not turns:
        return None, "分人没有返回任何片段"

    assigned = assign(words, turns)
    segs = rebuild_segments(assigned)

    new = dict(tr)
    new["segments"] = segs
    new["word_segments"] = [
        {"start": s, "end": e, "word": w, "speaker": lab}
        for (s, e, lab, w) in assigned
    ]
    new["text"] = "".join(w for _, _, _, w in assigned).strip()
    new["speaker_count"] = len({t[2] for t in turns})
    return new, None


def markdown(job, tr):
    lines = [f"# {job['title']}", ""]
    labels = sorted({s['speaker'] for s in tr['segments'] if s.get('speaker')})
    mapping = {lab: chr(ord('A') + i) for i, lab in enumerate(labels)}
    for s in tr["segments"]:
        who = mapping.get(s.get("speaker"), "?")
        t = int(s["start"])
        lines.append(f"**[{t//60:02d}:{t%60:02d}] {who}**  {s['text']}")
        lines.append("")
    return "\n".join(lines)


def write_db(conn, job, new_tr):
    os.makedirs(BACKUP, exist_ok=True)
    bak = os.path.join(BACKUP, f"{job['id']}.orig.json")
    if not os.path.exists(bak) and job["transcript"] is not None:
        with open(bak, "w", encoding="utf-8") as f:
            json.dump(job["transcript"], f, ensure_ascii=False)
    conn.execute(
        "UPDATE transcription_jobs SET transcript=?, diarize=1 WHERE id=?",
        (json.dumps(new_tr, ensure_ascii=False), job["id"]),
    )
    conn.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--model", default="pyannote/speaker-diarization-3.1")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--shard", default="", help="k/n 只处理第 k 份（0 起，按 id 哈希）")
    ap.add_argument("--force", action="store_true", help="已分过的人也重做")
    ap.add_argument("--ids-file", default="", help="从文件读 id 列表（每行一个，支持前缀），用于并行时人工均分")
    a = ap.parse_args()

    conn = open_db()

    if a.revert:
        bak = os.path.join(BACKUP, f"{a.job}.orig.json")
        if not os.path.exists(bak):
            raise SystemExit("没有备份文件")
        with open(bak, encoding="utf-8") as f:
            orig = json.load(f)
        conn.execute("UPDATE transcription_jobs SET transcript=?, diarize=0 WHERE id LIKE ?",
                     (json.dumps(orig, ensure_ascii=False), a.job[:8] + "%"))
        conn.commit()
        print("已回滚", a.job)
        return

    if a.ids_file:
        with open(a.ids_file, encoding="utf-8") as f:
            wanted = [ln.strip() for ln in f if ln.strip()]
        jobs = [j for j in wanted if j]
    elif a.job:
        jobs = [a.job]
    elif a.all:
        rows = conn.execute(
            "SELECT id FROM transcription_jobs WHERE transcript IS NOT NULL AND transcript != '' AND (diarize IS NULL OR diarize=0) ORDER BY created_at"
        ).fetchall()
        jobs = [r[0] for r in rows]
        if a.shard:
            k, n = [int(x) for x in a.shard.split("/")]
            # 按 id 哈希分片：列表随时间变化也不会重叠
            jobs = [j for j in jobs if int(j[:8], 16) % n == k]
        if a.limit:
            jobs = jobs[: a.limit]
    else:
        raise SystemExit("需要 --job 或 --all")

    print(f"待处理 {len(jobs)} 个", flush=True)
    ok = skip = fail = 0
    for i, jid in enumerate(jobs, 1):
        t0 = time.time()
        # 内存护栏：低于 2.5GB 可用就等一下，避免和 Scriberr 队列一起 OOM
        try:
            with open("/proc/meminfo") as mf:
                avail = int([l for l in mf if l.startswith("MemAvailable")][0].split()[1]) // 1024
            if avail < 2500:
                print(f"内存可用 {avail}MB，等待 60s", flush=True)
                time.sleep(60)
        except Exception:
            pass
        try:
            job = load_job(conn, jid)
            if job["diarize"] == 1 and not a.force:
                skip += 1
                continue
            if not os.path.exists(audio_path_of(job)):
                skip += 1
                print(f"[{i}/{len(jobs)}] {jid[:8]} 跳过：音频不存在", flush=True)
                continue
            new_tr, err = speakerize(job, a.model)
            if err:
                skip += 1
                print(f"[{i}/{len(jobs)}] {jid[:8]} 跳过：{err}", flush=True)
                continue
            os.makedirs(BACKUP, exist_ok=True)
            rel = os.path.join(BACKUP, f"{job['id']}.md")
            with open(rel, "w", encoding="utf-8") as f:
                f.write(markdown(job, new_tr))
            if a.write:
                write_db(conn, job, new_tr)
            ok += 1
            if not a.quiet:
                spk = Counter(s["speaker"] for s in new_tr["segments"])
                print(f"[{i}/{len(jobs)}] {jid[:8]} ok {len(new_tr['segments'])} 轮 {dict(spk)} "
                      f"{time.time()-t0:.0f}s", flush=True)
        except Exception as e:  # noqa: BLE001
            fail += 1
            print(f"[{i}/{len(jobs)}] {jid[:8]} 失败：{type(e).__name__}: {e}", flush=True)
    print(f"完成 ok={ok} skip={skip} fail={fail}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
