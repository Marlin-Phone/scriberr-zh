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

自动模式（由 scriberr 主进程拉起，常驻）：
  python speakerize.py --daemon
  模型只加载一次；只挑 status=completed 且 transcript 里没有
  "speakerize": true 的任务；有转写在跑时自动让路，内存不足时等待。
  处理成功写入 speakerize=true，失败写入 speakerize_failed=<原因>，
  避免死循环重试同一个坏任务（要重试先 --retry-failed）。
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
from collections import Counter

# torch>=2.6 的 weights_only 默认 True，会导致 pyannote 权重 UnpicklingError；
# 必须在导入 torch 之前设置（常驻模式由 Go 主进程拉起时也生效）
os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

import numpy as np  # noqa: E402

DB = os.environ.get("SCRIBERR_DB", "/app/data/scriberr.db")
BACKUP = os.environ.get("SCRIBERR_SPEAKERIZE_BACKUP", "/app/data/temp/speakerized")
AUDIO_ROOT = os.environ.get("SCRIBERR_AUDIO_ROOT", "/app/data/uploads")

PAD = 1.5          # 词两侧的平滑窗口（秒）
MERGE_GAP = 0.6    # 相邻同人段合并阈值（秒）
MIN_RUN_SEC = 2.5   # 短于此时长
MIN_RUN_CHARS = 10  # 且短于这么多字，视为边界抖动，并入上一段


ACTIVE_STATUSES = ("processing", "queued", "pending")
SPK_MARK = '"speakerize": true'
SPK_FAIL = '"speakerize_failed"'


def iso_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def mem_available_mb():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return None


def active_transcriptions(conn, window_min=15):
    """只看最近仍在动的转写任务；上次进程被 kill 留下的 processing/pending 僵尸不算。"""
    q = ("SELECT COUNT(*) FROM transcription_jobs WHERE status IN (%s) "
         "AND updated_at >= datetime('now', ?)" % ",".join("?" * len(ACTIVE_STATUSES)))
    try:
        return conn.execute(q, (*ACTIVE_STATUSES, f"-{int(window_min)} minutes")).fetchone()[0]
    except Exception:
        # 时间格式异常时退回不看时间窗口，宁可让路
        q2 = "SELECT COUNT(*) FROM transcription_jobs WHERE status IN (%s)" % ",".join("?" * len(ACTIVE_STATUSES))
        try:
            return conn.execute(q2, ACTIVE_STATUSES).fetchone()[0]
        except Exception:
            return 0


def pending_jobs(conn, limit=1):
    """status=completed、有词级时间戳、还没逐轮分过、也没失败标记的任务。"""
    rows = conn.execute(
        "SELECT id FROM transcription_jobs WHERE status='completed' "
        "AND transcript IS NOT NULL AND transcript != '' "
        "AND instr(transcript, 'word_segments') > 0 "
        "AND instr(transcript, ?) = 0 "
        "AND instr(transcript, ?) = 0 "
        "ORDER BY created_at DESC LIMIT ?",
        (SPK_MARK, SPK_FAIL, limit),
    ).fetchall()
    return [r[0] for r in rows]


def mark_failed(conn, jid, msg):
    try:
        row = conn.execute("SELECT transcript FROM transcription_jobs WHERE id=?", (jid,)).fetchone()
        if not row or not row[0]:
            return
        tr = json.loads(row[0])
        tr["speakerize_failed"] = str(msg)[:300]
        tr["speakerize_at"] = iso_now()
        conn.execute(
            "UPDATE transcription_jobs SET transcript=? WHERE id=?",
            (json.dumps(tr, ensure_ascii=False), jid),
        )
        conn.commit()
    except Exception as e:  # noqa: BLE001
        print(f"{jid[:8]} 写失败标记出错：{e}", flush=True)


def _audio_duration(job):
    tr = job["transcript"] or {}
    segs = tr.get("segments") or []
    if segs:
        return float(segs[-1].get("end") or 0)
    words = tr.get("word_segments") or []
    if words:
        return float(words[-1].get("end") or 0)
    return 0.0


def process_one(conn, jid, args):
    """处理单个 job，返回 ok / skip:<原因> / fail:<原因>，与批量模式共用。"""
    job = load_job(conn, jid)
    if job["diarize"] == 1 and getattr(args, "force", False) is False and (job["transcript"] or {}).get("speakerize"):
        return "skip:已分过"
    audio = audio_path_of(job)
    if not os.path.exists(audio):
        mark_failed(conn, job["id"], "音频不存在")
        return "skip:音频不存在"
    maxdur = float(getattr(args, "max_duration", 0) or 0)
    if maxdur and _audio_duration(job) > maxdur:
        mark_failed(conn, job["id"], f"duration>{maxdur}s")
        return "skip:超过单次时长上限"
    try:
        new_tr, err, emb_map = speakerize(job, args.model)
        if err:
            mark_failed(conn, job["id"], err)
            return f"skip:{err}"
        os.makedirs(BACKUP, exist_ok=True)
        with open(os.path.join(BACKUP, f"{job['id']}.md"), "w", encoding="utf-8") as f:
            f.write(markdown(job, new_tr))
        matched = {}
        if getattr(args, "write", False):
            write_db(conn, job, new_tr)
            saved = save_embeddings(conn, job["id"], emb_map)
            matched = match_identities(conn, emb_map)
            if matched:
                apply_identity_names(conn, job["id"], matched)
                # 让导出/摘要也能用到真名
                new_tr["speaker_names"] = matched
            print(f"{job['id'][:8]} 声纹 {saved} 个，认出 {len(matched)} 个", flush=True)
        spk = Counter(s["speaker"] for s in new_tr["segments"])
        print(f"{job['id'][:8]} ok {len(new_tr['segments'])} 轮 {dict(spk)}", flush=True)
        return "ok"
    except Exception as e:  # noqa: BLE001
        mark_failed(conn, job["id"], f"{type(e).__name__}: {e}")
        return f"fail:{type(e).__name__}: {e}"


def daemon(args):
    """常驻模式：模型只加载一次，串行处理队列，给转写让路。"""
    import signal

    stop = {"v": False}

    def _stop(signum, frame):  # noqa: ARG001
        stop["v"] = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    if not args.write:
        print("daemon 模式强制 write=True（否则永远处理不完）", flush=True)
        args.write = True
    conn = open_db()
    print(
        f"speakerize daemon 启动 poll={args.poll}s min_mem={args.min_available_mb}MB "
        f"model={args.model} write={args.write}",
        flush=True,
    )
    conn.execute("SELECT 1").fetchone()
    while not stop["v"]:
        try:
            if args.yield_to_transcription:
                n = active_transcriptions(conn)
                if n > 0:
                    time.sleep(args.poll)
                    continue
            mb = mem_available_mb()
            if mb is not None and mb < args.min_available_mb:
                print(f"内存可用 {mb}MB < {args.min_available_mb}MB，等待", flush=True)
                time.sleep(max(args.poll, 30))
                continue
            jobs = pending_jobs(conn, 1)
            if not jobs:
                time.sleep(args.poll)
                continue
            jid = jobs[0]
            res = process_one(conn, jid, args)
            if res != "ok":
                print(f"daemon {jid[:8]} {res}", flush=True)
        except sqlite3.OperationalError as e:
            print(f"数据库繁忙：{e}", flush=True)
            time.sleep(args.poll)
        except Exception as e:  # noqa: BLE001
            print(f"daemon 异常 {type(e).__name__}: {e}", flush=True)
            time.sleep(args.poll)
    print("speakerize daemon 停止", flush=True)
    return 0


def ensure_voiceprint_tables(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS job_speaker_embeddings ("
        "job_id varchar(36) NOT NULL, speaker_label varchar(50) NOT NULL, "
        "embedding blob, dim integer, created_at datetime, "
        "PRIMARY KEY (job_id, speaker_label))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS speaker_identities ("
        "id varchar(36) PRIMARY KEY, name varchar(100) NOT NULL UNIQUE, "
        "embedding blob, dim integer, samples integer DEFAULT 1, "
        "created_at datetime, updated_at datetime)"
    )
    conn.commit()


def save_embeddings(conn, job_id, emb_map):
    """把这条录音每个 speaker 的声纹向量存起来，供「命名入库」和「自动认人」用。"""
    if not emb_map:
        return 0
    ensure_voiceprint_tables(conn)
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    n = 0
    for lab, vec in emb_map.items():
        try:
            arr = np.asarray(vec, dtype="float32").reshape(-1)
        except Exception:
            continue
        conn.execute(
            "INSERT INTO job_speaker_embeddings(job_id, speaker_label, embedding, dim, created_at) "
            "VALUES(?,?,?,?,?) ON CONFLICT(job_id, speaker_label) DO UPDATE SET "
            "embedding=excluded.embedding, dim=excluded.dim",
            (job_id, lab, arr.tobytes(), int(arr.size), now),
        )
        n += 1
    conn.commit()
    return n


def match_identities(conn, emb_map, threshold=None):
    """把本条的 speaker 和全局声纹库比对，返回 {label: name}。"""
    if threshold is None:
        try:
            threshold = float(os.environ.get("SPEAKER_MATCH_THRESHOLD", "0.72"))
        except ValueError:
            threshold = 0.72
    try:
        rows = conn.execute("SELECT id, name, embedding, dim FROM speaker_identities").fetchall()
    except sqlite3.Error:
        return {}
    if not rows:
        return {}
    known = []
    for _id, name, blob, dim in rows:
        if not blob:
            continue
        v = np.frombuffer(blob, dtype="<f4")
        nv = float(np.linalg.norm(v)) or 1.0
        known.append((name, v, nv))
    out = {}
    for lab, vec in emb_map.items():
        v = np.asarray(vec, dtype="float32").reshape(-1)
        nv = float(np.linalg.norm(v)) or 1.0
        best = None
        for name, kv, knv in known:
            if kv.size != v.size:
                continue
            score = float(np.dot(v, kv) / (nv * knv))
            if best is None or score > best[0]:
                best = (score, name)
        if best and best[0] >= threshold:
            out[lab] = best[1]
    return out


def apply_identity_names(conn, job_id, names):
    """命中的说话人写入 speaker_mappings（只填空，不覆盖手工改过的名字）。"""
    if not names:
        return 0
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    n = 0
    for lab, name in names.items():
        row = conn.execute(
            "SELECT 1 FROM speaker_mappings WHERE transcription_job_id=? AND original_speaker=?",
            (job_id, lab),
        ).fetchone()
        if row:
            continue
        conn.execute(
            "INSERT INTO speaker_mappings(transcription_job_id, original_speaker, custom_name, created_at, updated_at) "
            "VALUES(?,?,?,?,?)",
            (job_id, lab, name, now, now),
        )
        n += 1
    conn.commit()
    return n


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
    labels = list(ann.labels())
    vecs = getattr(out, "speaker_embeddings", None)
    emb_map = {}
    if vecs is not None:
        for i, lab in enumerate(labels):
            if i < len(vecs):
                emb_map[str(lab)] = vecs[i]
    turns = [(s.start, s.end, lab) for s, _, lab in ann.itertracks(yield_label=True)]
    return turns, emb_map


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
        return None, "没有转写文本", {}
    words = tr.get("word_segments") or []
    if not words:
        return None, "没有词级时间戳，无法按人切分", {}

    turns, emb_map = diarize(audio_path_of(job), model_name)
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
    new["speakerize"] = True
    new["speakerize_at"] = iso_now()
    new["speakerize_model"] = model_name
    return new, None, emb_map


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
    ap.add_argument("--daemon", action="store_true", help="常驻模式：轮询 DB，自动处理新完成的任务")
    ap.add_argument("--poll", type=int, default=20, help="常驻模式轮询间隔（秒）")
    ap.add_argument("--min-available-mb", type=int, default=3000, help="常驻模式内存护栏（MB）")
    ap.add_argument("--max-duration", type=float, default=0, help="单条音频时长上限（秒），0=不限")
    ap.add_argument("--retry-failed", action="store_true", help="清除 speakerize_failed 标记以便重试")
    ap.add_argument("--backfill-markers", action="store_true",
                    help="把已是逐轮（段数≈时长/25）的旧任务补上 speakerize 标记，避免重复计算")
    ap.add_argument("--yield-to-transcription", action="store_true", default=True,
                    help="有转写任务在跑时让路（默认开）")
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

    if a.retry_failed:
        rows = conn.execute(
            "SELECT id, transcript FROM transcription_jobs WHERE instr(transcript, ?) > 0",
            (SPK_FAIL,),
        ).fetchall()
        cleared = 0
        for jid, tr in rows:
            try:
                d = json.loads(tr)
            except Exception:
                continue
            d.pop("speakerize_failed", None)
            d.pop("speakerize_at", None)
            conn.execute("UPDATE transcription_jobs SET transcript=? WHERE id=?",
                         (json.dumps(d, ensure_ascii=False), jid))
            cleared += 1
        conn.commit()
        print(f"已清除 {cleared} 个失败标记", flush=True)
        return 0

    if a.backfill_markers:
        rows = conn.execute(
            "SELECT id, transcript FROM transcription_jobs WHERE status='completed' "
            "AND transcript IS NOT NULL AND instr(transcript, 'word_segments') > 0 "
            "AND instr(transcript, ?) = 0", (SPK_MARK,)).fetchall()
        marked = 0
        for jid, raw in rows:
            try:
                tr = json.loads(raw)
            except Exception:
                continue
            segs = tr.get("segments") or []
            if len(segs) < 4:
                continue
            dur = float(segs[-1].get("end") or 0)
            if not dur or len(segs) < max(4.0, dur / 25.0):
                continue
            if not any(s.get("speaker") for s in segs):
                continue
            tr["speakerize"] = True
            tr["speakerize_at"] = iso_now()
            tr["speakerize_model"] = "backfill"
            conn.execute("UPDATE transcription_jobs SET transcript=? WHERE id=?",
                         (json.dumps(tr, ensure_ascii=False), jid))
            marked += 1
        conn.commit()
        print(f"已补标记 {marked} 条（共检查 {len(rows)} 条）", flush=True)
        return 0

    if a.daemon:
        return daemon(a)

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
        try:
            with open("/proc/meminfo") as mf:
                avail = int([l for l in mf if l.startswith("MemAvailable")][0].split()[1]) // 1024
            if avail < a.min_available_mb:
                print(f"内存可用 {avail}MB，等待 60s", flush=True)
                time.sleep(60)
        except Exception:
            pass
        try:
            job = load_job(conn, jid)
            if job["diarize"] == 1 and not a.force and (job["transcript"] or {}).get("speakerize"):
                skip += 1
                continue
        except SystemExit:
            skip += 1
            continue
        res = process_one(conn, jid, a)
        if res == "ok":
            ok += 1
            print(f"[{i}/{len(jobs)}] {jid[:8]} {res} {time.time()-t0:.0f}s", flush=True)
        elif res.startswith("skip"):
            skip += 1
            print(f"[{i}/{len(jobs)}] {jid[:8]} {res}", flush=True)
        else:
            fail += 1
            print(f"[{i}/{len(jobs)}] {jid[:8]} {res}", flush=True)
    print(f"完成 ok={ok} skip={skip} fail={fail}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
