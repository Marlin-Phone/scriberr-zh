/* eslint-disable react-refresh/only-export-components -- Provider 与 useT 需同文件导出，避免上下文分裂 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Locale = "zh-CN" | "en";

const STORAGE_KEY = "scriberr-zh.locale";

/**
 * 翻译表：key 用点号分组，值为纯文本。
 * 加新文案时同时补 zh-CN 与 en，缺英文时回退到 key 本身（会在界面上露出来，方便发现）。
 */
const zhCN: Record<string, string> = {
	"common.cancel": "取消",
	"common.save": "保存",
	"common.saving": "保存中…",
	"common.delete": "删除",
	"common.close": "关闭",
	"common.confirm": "确认",
	"common.loading": "加载中…",
	"common.copy": "复制",
	"common.language": "语言",
	"summary.useDefaultModel": "此模板使用当前默认摘要模型。",
	"summary.modelRequired": "尚未设置默认摘要模型，请在设置中编辑此模板并选择模型。",

	"header.addAudio": "添加音频",
	"header.quickTranscribe": "快速转写",
	"header.quickTranscribeDesc": "不保存，直接出文字",
	"header.youtubeUrl": "YouTube 链接",
	"header.youtubeDesc": "从 YouTube 下载音频",
	"header.uploadFiles": "上传文件",
	"header.uploadFilesDesc": "选择一个或多个音频文件",
	"header.uploadVideos": "上传视频",
	"header.uploadVideosDesc": "从视频文件里提取音频",
	"header.recordAudio": "录音",
	"header.recordAudioDesc": "用麦克风录制",
	"header.recordSystemAudio": "录制系统声音",
	"header.recordSystemAudioDesc": "采集屏幕 + 麦克风",
	"header.multiTrack": "多轨音频",
	"header.multiTrackDesc": "按说话人上传多轨",
	"header.openMenu": "打开菜单",
	"header.home": "首页",
	"header.settings": "设置",
	"header.logout": "退出登录",
	"header.alertVideo": "检测到视频文件，请用「上传视频」上传：{names}",
	"header.alertNoAudio": "没有找到可用的音频文件，请选择音频格式（.mp3 / .wav / .flac / .m4a / .aac / .ogg）",

	"auth.loginTitle": "登录",
	"auth.loginSubtitle": "登录以使用你的转写库",
	"auth.username": "用户名",
	"auth.password": "密码",
	"auth.login": "登录",
	"auth.loggingIn": "登录中…",
	"auth.registerTitle": "创建管理员账号",
	"auth.registerSubtitle": "首次使用需要注册一个账号（单用户系统）",
	"auth.confirmPassword": "确认密码",
	"auth.register": "注册",
	"auth.registering": "注册中…",
	"auth.onlyAccount": "这是唯一可以访问此实例的账号",
	"common.toggleTheme": "切换主题",
	"auth.passwordMismatch": "两次输入的密码不一致",
	"auth.passwordTooShort": "密码至少 8 位",
	"auth.haveAccount": "已有账号？去登录",
	"auth.noAccount": "还没有账号？去注册",

	"speaker.saveToLibrary": "存入声纹库",
	"speaker.saveToLibraryHint": "下次遇到同一个人会自动认出，不用再手动命名。",
	"dashboard.view.list": "列表",
	"dashboard.view.timeline": "时间轴",
	"dashboard.today": "今天",
	"dashboard.yesterday": "昨天",
	"dashboard.daySummary": "{count} 条 · {duration}",
	"dashboard.dayCount": "{count} 条",
	"dashboard.title": "音频库",
	"dashboard.subtitle": "上传、转写、检索你的录音",
	"dashboard.empty": "还没有音频。点右上角的 + 上传，或把文件拖进来。",
	"dashboard.search": "搜索标题…",
	"dashboard.uploading": "上传中 {percent}%",
	"dashboard.status.completed": "已完成",
	"dashboard.status.processing": "转写中",
	"dashboard.status.uploaded": "待转写",
	"dashboard.status.failed": "失败",
	"dashboard.status.pending": "排队中",
	"dashboard.col.title": "标题",
	"dashboard.col.status": "状态",
	"dashboard.col.duration": "时长",
	"dashboard.col.created": "创建时间",
	"dashboard.deleteConfirm": "确定删除这条录音及其转写吗？此操作不可恢复。",

	"dashboard.searchRecordings": "搜索录音标题…",
	"dashboard.emptyTitle": "没有找到录音",
	"dashboard.emptyDesc": "上传一个音频文件，或直接开始录音。",
	"dashboard.tipMultiTrackProcessing": "多轨处理中",
	"dashboard.tipCompleted": "已完成",
	"dashboard.tipProcessing": "转写中",
	"dashboard.tipFailed": "失败",
	"dashboard.tipUploaded": "已上传（可转写）",
	"dashboard.tipUnknown": "未知状态",
	"dashboard.tipTranscribe": "开始转写",
	"dashboard.tipTranscribeAdvanced": "高级转写",
	"dashboard.tipStop": "停止转写",
	"dashboard.tipDelete": "删除",
	"dashboard.selected": "已选 {count} 条",
	"dashboard.tipTranscribeSelected": "转写所选",
	"dashboard.tipDeleteSelected": "删除所选",
	"dashboard.tipClearSelection": "取消选择",
	"dashboard.confirmTitle": "确定吗？",
	"dashboard.confirmDesc": "删除后无法恢复。",

	"detail.menu.timeline": "时间轴视图",
	"detail.menu.compact": "纯文字视图",
	"detail.menu.timelineNoTs": "时间轴视图（无时间戳）",
	"detail.menu.autoScrollOn": "自动滚动：开",
	"detail.menu.autoScrollOff": "自动滚动：关",
	"detail.menu.notes": "笔记",
	"detail.menu.chat": "与录音对话",
	"detail.menu.summary": "生成摘要",
	"detail.menu.downloadSrt": "下载 SRT",
	"detail.menu.downloadText": "下载文本",
	"detail.menu.downloadJson": "下载 JSON",
	"detail.menu.executionInfo": "执行信息",
	"detail.menu.viewLogs": "查看日志",
	"detail.chat": "对话",
	"detail.playing": "播放中",
	"detail.ready": "已就绪",
	"detail.speakers": "说话人",
	"detail.renameSpeakers": "重命名说话人",
	"detail.audioError": "音频加载失败，请刷新页面或重新登录。",

	"auth.welcomeBack": "欢迎回来",
	"auth.welcomeSub": "登录后继续使用你的转写空间",
	"auth.usernamePlaceholder": "输入用户名",
	"auth.passwordPlaceholder": "输入密码",
	"auth.footer": "为你自己的转写空间提供安全认证",
	"auth.loginFailed": "登录失败",
	"auth.networkError": "网络异常，请稍后重试",
	"auth.setupWelcome": "欢迎使用 Scriberr 中文版",
	"auth.setupSub": "创建管理员账号即可开始",
	"auth.usernameHint": "用户名（3-50 个字符）",
	"auth.passwordHint": "设置一个强密码",
	"auth.pwRequirements": "密码要求：",
	"auth.pwMinLen": "至少 8 位",
	"auth.pwUpper": "含一个大写字母",
	"auth.pwLower": "含一个小写字母",
	"auth.pwNum": "含一个数字",
	"auth.pwSpecial": "含一个特殊字符",
	"auth.confirmPlaceholder": "再次输入密码",
	"auth.createAccount": "创建管理员账号",
	"auth.creatingAccount": "创建中…",
	"auth.adminNote": "该账号拥有此实例的完整管理员权限",

	"settings.subtitle": "管理账号、转写配置与 AI 设置",
	"settings.tab.transcription": "转写",
	"settings.tab.llms": "LLM",
	"settings.tab.cliWatcher": "命令行监听",
	"settings.summaryHeading": "摘要模板",
	"settings.summaryDesc": "创建与管理用于总结转写的提示词",

	"settings.title": "设置",
	"settings.tab.account": "账号",
	"settings.tab.apiKeys": "API 密钥",
	"settings.tab.llm": "AI / LLM",
	"settings.tab.summary": "摘要",
	"settings.tab.profiles": "转写配置",
	"settings.tab.cli": "命令行",
};

const en: Record<string, string> = {
	"common.cancel": "Cancel",
	"common.save": "Save",
	"common.saving": "Saving…",
	"common.delete": "Delete",
	"common.close": "Close",
	"common.confirm": "Confirm",
	"common.loading": "Loading…",
	"common.copy": "Copy",
	"common.language": "Language",
	"summary.useDefaultModel": "This template uses the current default summary model.",
	"summary.modelRequired": "No default summary model is set. Edit this template in Settings and choose a model.",

	"header.addAudio": "Add audio",
	"header.quickTranscribe": "Quick Transcribe",
	"header.quickTranscribeDesc": "Fast transcribe without saving",
	"header.youtubeUrl": "YouTube URL",
	"header.youtubeDesc": "Download audio from YouTube",
	"header.uploadFiles": "Upload Files",
	"header.uploadFilesDesc": "Choose one or more audio files",
	"header.uploadVideos": "Upload Videos",
	"header.uploadVideosDesc": "Extract audio from video files",
	"header.recordAudio": "Record Audio",
	"header.recordAudioDesc": "Record using microphone",
	"header.recordSystemAudio": "Record System Audio",
	"header.recordSystemAudioDesc": "Capture screen + microphone",
	"header.multiTrack": "Multi-Track Audio",
	"header.multiTrackDesc": "Upload multiple speaker tracks",
	"header.openMenu": "Open menu",
	"header.home": "Home",
	"header.settings": "Settings",
	"header.logout": "Logout",
	"header.alertVideo": "Video files detected. Please use \"Upload Videos\" instead of \"Upload Files\": {names}",
	"header.alertNoAudio": "No valid audio files found. Please select audio files (.mp3, .wav, .flac, .m4a, .aac, .ogg)",

	"auth.loginTitle": "Sign in",
	"auth.loginSubtitle": "Sign in to access your library",
	"auth.username": "Username",
	"auth.password": "Password",
	"auth.login": "Sign in",
	"auth.loggingIn": "Signing in…",
	"auth.registerTitle": "Create admin account",
	"auth.registerSubtitle": "Register the first account (single-user system)",
	"auth.confirmPassword": "Confirm password",
	"auth.register": "Register",
	"auth.registering": "Registering…",
	"auth.onlyAccount": "This will be the only account that can access this instance",
	"common.toggleTheme": "Toggle theme",
	"auth.passwordMismatch": "Passwords do not match",
	"auth.passwordTooShort": "Password must be at least 8 characters",
	"auth.haveAccount": "Already have an account? Sign in",
	"auth.noAccount": "No account yet? Register",

	"speaker.saveToLibrary": "Save to voiceprint library",
	"speaker.saveToLibraryHint": "The same person will be recognized automatically in future recordings.",
	"dashboard.view.list": "List",
	"dashboard.view.timeline": "Timeline",
	"dashboard.today": "Today",
	"dashboard.yesterday": "Yesterday",
	"dashboard.daySummary": "{count} items · {duration}",
	"dashboard.dayCount": "{count} items",
	"dashboard.title": "Library",
	"dashboard.subtitle": "Upload, transcribe and search your recordings",
	"dashboard.empty": "No audio yet. Click + in the top right, or drop files here.",
	"dashboard.search": "Search titles…",
	"dashboard.uploading": "Uploading {percent}%",
	"dashboard.status.completed": "Completed",
	"dashboard.status.processing": "Transcribing",
	"dashboard.status.uploaded": "Queued",
	"dashboard.status.failed": "Failed",
	"dashboard.status.pending": "Pending",
	"dashboard.col.title": "Title",
	"dashboard.col.status": "Status",
	"dashboard.col.duration": "Duration",
	"dashboard.col.created": "Created",
	"dashboard.deleteConfirm": "Delete this recording and its transcript? This cannot be undone.",

	"dashboard.searchRecordings": "Search recordings...",
	"dashboard.emptyTitle": "No recordings found",
	"dashboard.emptyDesc": "Upload an audio file or start a recording to get started.",
	"dashboard.tipMultiTrackProcessing": "Processing Multi-Track",
	"dashboard.tipCompleted": "Completed",
	"dashboard.tipProcessing": "Processing",
	"dashboard.tipFailed": "Failed",
	"dashboard.tipUploaded": "Uploaded (Ready to Transcribe)",
	"dashboard.tipUnknown": "Unknown Status",
	"dashboard.tipTranscribe": "Transcribe",
	"dashboard.tipTranscribeAdvanced": "Transcribe (Advanced)",
	"dashboard.tipStop": "Stop Transcription",
	"dashboard.tipDelete": "Delete",
	"dashboard.selected": "Selected: {count}",
	"dashboard.tipTranscribeSelected": "Transcribe Selected",
	"dashboard.tipDeleteSelected": "Delete Selected",
	"dashboard.tipClearSelection": "Clear Selection",
	"dashboard.confirmTitle": "Are you sure?",
	"dashboard.confirmDesc": "This action cannot be undone.",

	"detail.menu.timeline": "Timeline View",
	"detail.menu.compact": "Compact View",
	"detail.menu.timelineNoTs": "Timeline View (No timestamps)",
	"detail.menu.autoScrollOn": "Auto Scroll On",
	"detail.menu.autoScrollOff": "Auto Scroll Off",
	"detail.menu.notes": "Notes",
	"detail.menu.chat": "Chat with Audio",
	"detail.menu.summary": "AI Summary",
	"detail.menu.downloadSrt": "Download SRT",
	"detail.menu.downloadText": "Download Text",
	"detail.menu.downloadJson": "Download JSON",
	"detail.menu.executionInfo": "Execution Info",
	"detail.menu.viewLogs": "View Logs",
	"detail.chat": "Chat",
	"detail.playing": "Playing",
	"detail.ready": "Ready",
	"detail.speakers": "Speakers",
	"detail.renameSpeakers": "Rename Speakers",
	"detail.audioError": "Unable to load audio stream.",

	"auth.welcomeBack": "Welcome back",
	"auth.welcomeSub": "Sign in to continue to your workspace",
	"auth.usernamePlaceholder": "Enter your username",
	"auth.passwordPlaceholder": "Enter your password",
	"auth.footer": "Secure authentication for your transcription workspace",
	"auth.loginFailed": "Login failed",
	"auth.networkError": "Network error. Please try again.",
	"auth.setupWelcome": "Welcome to Scriberr",
	"auth.setupSub": "Create your admin account to get started",
	"auth.usernameHint": "Choose a username (3-50 characters)",
	"auth.passwordHint": "Create a secure password",
	"auth.pwRequirements": "Password Requirements:",
	"auth.pwMinLen": "At least 8 characters",
	"auth.pwUpper": "One uppercase letter",
	"auth.pwLower": "One lowercase letter",
	"auth.pwNum": "One number",
	"auth.pwSpecial": "One special character",
	"auth.confirmPlaceholder": "Confirm your password",
	"auth.createAccount": "Create Admin Account",
	"auth.creatingAccount": "Creating Account...",
	"auth.adminNote": "This account will have full administrative access to your Scriberr instance",

	"settings.subtitle": "Manage your account settings and transcription profiles.",
	"settings.tab.transcription": "Transcription",
	"settings.tab.llms": "LLMs",
	"settings.tab.cliWatcher": "CLI Watcher",
	"settings.summaryHeading": "Summarization Templates",
	"settings.summaryDesc": "Create and manage prompts used to summarize transcripts.",

	"settings.title": "Settings",
	"settings.tab.account": "Account",
	"settings.tab.apiKeys": "API Keys",
	"settings.tab.llm": "AI / LLM",
	"settings.tab.summary": "Summary",
	"settings.tab.profiles": "Profiles",
	"settings.tab.cli": "CLI",
};

export const dictionaries: Record<Locale, Record<string, string>> = { "zh-CN": zhCN, en };

export const localeLabels: Record<Locale, string> = { "zh-CN": "中文", en: "English" };

function detectLocale(): Locale {
	try {
		const saved = localStorage.getItem(STORAGE_KEY);
		if (saved === "zh-CN" || saved === "en") return saved;
	} catch {
		/* 忽略：隐私模式下 localStorage 可能不可用 */
	}
	// 中文增强版默认中文；想跟随浏览器语言的用户可以在菜单里切换（会记住）
	return "zh-CN";
}

interface I18nValue {
	locale: Locale;
	setLocale: (locale: Locale) => void;
	t: (key: string, params?: Record<string, string | number>) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
	const [locale, setLocaleState] = useState<Locale>(() => detectLocale());

	useEffect(() => {
		document.documentElement.lang = locale;
	}, [locale]);

	const setLocale = useCallback((next: Locale) => {
		setLocaleState(next);
		try {
			localStorage.setItem(STORAGE_KEY, next);
		} catch {
			/* 忽略 */
		}
	}, []);

	const t = useCallback(
		(key: string, params?: Record<string, string | number>) => {
			const raw = dictionaries[locale][key] ?? dictionaries.en[key];
			if (raw === undefined) return key;
			if (!params) return raw;
			return raw.replace(/\{(\w+)\}/g, (_, name) => String(params[name] ?? `{${name}}`));
		},
		[locale],
	);

	const value = useMemo<I18nValue>(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

	return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useT(): I18nValue {
	const ctx = useContext(I18nContext);
	if (!ctx) throw new Error("useT() 必须在 <I18nProvider> 内使用");
	return ctx;
}
