package service

import (
	"bufio"
	"context"
	"io"
	"os"
	"os/exec"
	"strings"
	"time"

	"scriberr/pkg/logger"
)

// StartSpeakerizeDaemon 启动「逐轮说话人」后处理常驻进程。
//
// 背景：whisperx 自带的 pyannote 分人只给 30 秒左右的整段贴一个 speaker，
// 一段里换了好几个人也看不出来。tools/speakerize.py 会用词级时间戳把每个词
// 归属到人，再按人重新切段，界面上才是逐句对话。
//
// 这个守护进程负责让它在转写完成后自动跑起来，而不是靠人工批处理：
//   - 模型只加载一次（加载一次要 60~90 秒）
//   - 轮询 DB，只挑 status=completed 且还没被逐轮处理过的任务
//   - 有转写任务在跑时自动让路；内存不足时等待，避免和历史 OOM 一样
//
// 通过环境变量控制：
//
//	SPEAKERIZE_AUTO=false            关闭（默认开启）
//	SPEAKERIZE_SCRIPT=path           speakerize.py 位置
//	SPEAKERIZE_PYTHON=path           解释器（默认镜像内的 pyannote venv）
//	SPEAKERIZE_MODEL=name            pyannote 模型
//	SPEAKERIZE_POLL=20               轮询间隔（秒）
//	SPEAKERIZE_MIN_AVAILABLE_MB=3000 内存护栏
//	SPEAKERIZE_MAX_DURATION=0        单条时长上限（秒，0=不限）
func StartSpeakerizeDaemon(ctx context.Context) {
	if strings.EqualFold(strings.TrimSpace(os.Getenv("SPEAKERIZE_AUTO")), "false") {
		logger.Info("speakerize daemon disabled", "reason", "SPEAKERIZE_AUTO=false")
		return
	}

	script := firstExistingFile(
		os.Getenv("SPEAKERIZE_SCRIPT"),
		"/app/tools/speakerize.py",
		"tools/speakerize.py",
	)
	if script == "" {
		logger.Info("speakerize daemon skipped", "reason", "speakerize.py not found")
		return
	}

	python := firstExistingFile(
		os.Getenv("SPEAKERIZE_PYTHON"),
		"/app/whisperx-env/pyannote/.venv/bin/python",
		"python3",
		"/usr/bin/python3",
	)
	if python == "" {
		logger.Info("speakerize daemon skipped", "reason", "python interpreter not found")
		return
	}

	logger.Info("speakerize daemon starting", "python", python, "script", script)
	go superviseSpeakerize(ctx, python, script)
}

func superviseSpeakerize(ctx context.Context, python, script string) {
	backoff := 5 * time.Second
	for ctx.Err() == nil {
		start := time.Now()
		args := []string{script, "--daemon", "--write"}
		for _, kv := range [][2]string{
			{"SPEAKERIZE_MODEL", "--model"},
			{"SPEAKERIZE_POLL", "--poll"},
			{"SPEAKERIZE_MIN_AVAILABLE_MB", "--min-available-mb"},
			{"SPEAKERIZE_MAX_DURATION", "--max-duration"},
		} {
			if v := strings.TrimSpace(os.Getenv(kv[0])); v != "" {
				args = append(args, kv[1], v)
			}
		}

		cmd := exec.CommandContext(ctx, python, args...)
		cmd.Env = os.Environ()

		pr, pw := io.Pipe()
		cmd.Stdout = pw
		cmd.Stderr = pw

		if err := cmd.Start(); err != nil {
			_ = pw.Close()
			_ = pr.Close()
			logger.Error("speakerize daemon failed to start", "error", err)
			sleepCtx(ctx, backoff)
			if backoff < time.Minute {
				backoff *= 2
			}
			continue
		}

		go func() {
			scanner := bufio.NewScanner(pr)
			scanner.Buffer(make([]byte, 64*1024), 1024*1024)
			for scanner.Scan() {
				line := strings.TrimSpace(scanner.Text())
				if line != "" {
					logger.Info("speakerize", "line", line)
				}
			}
		}()

		err := cmd.Wait()
		_ = pw.Close()

		if ctx.Err() != nil {
			return
		}
		if time.Since(start) > 10*time.Minute {
			backoff = 5 * time.Second
		}
		logger.Error("speakerize daemon exited", "error", err, "restart_in", backoff.String())
		sleepCtx(ctx, backoff)
		if backoff < time.Minute {
			backoff *= 2
		}
	}
}

func firstExistingFile(candidates ...string) string {
	for _, c := range candidates {
		c = strings.TrimSpace(c)
		if c == "" {
			continue
		}
		if st, err := os.Stat(c); err == nil && !st.IsDir() {
			return c
		}
	}
	return ""
}

func sleepCtx(ctx context.Context, d time.Duration) {
	t := time.NewTimer(d)
	defer t.Stop()
	select {
	case <-ctx.Done():
	case <-t.C:
	}
}
