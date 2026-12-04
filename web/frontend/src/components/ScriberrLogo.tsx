/**
 * scriberr-zh 的品牌标识。
 *
 * 刻意不使用上游的 logo / 字形资源：MIT 覆盖的是代码，品牌标识属于原作者。
 * 这里用纯 CSS 画一个方块 + 文字，颜色沿用原来的品牌渐变，视觉上仍然连着，
 * 但一眼能看出是「另一个项目」。
 */
export function ScriberrLogo({ className = "", onClick }: { className?: string; onClick?: () => void }) {
	const clickable = typeof onClick === "function";

	return (
		<div
			className={`${className} flex items-center gap-2 ${clickable ? "cursor-pointer hover:opacity-90 focus:opacity-90 outline-none" : ""}`}
			role={clickable ? ("button" as const) : undefined}
			tabIndex={clickable ? 0 : undefined}
			onClick={onClick}
			onKeyDown={(e) => {
				if (!clickable) return;
				if (e.key === "Enter" || e.key === " ") {
					e.preventDefault();
					onClick?.();
				}
			}}
			aria-label="scriberr-zh"
		>
			<span className="flex h-8 sm:h-9 items-center justify-center rounded-lg bg-gradient-to-br from-[#FFAB40] to-[#FF3D00] px-2 text-[11px] sm:text-xs font-bold tracking-tight text-white shadow-sm select-none">
				中文
			</span>
			<span className="hidden sm:block font-display text-xl font-semibold tracking-tight bg-gradient-to-r from-[#FF6D00] via-[#E53935] to-[#C62828] bg-clip-text text-transparent select-none">
				scriberr-zh
			</span>
		</div>
	);
}
