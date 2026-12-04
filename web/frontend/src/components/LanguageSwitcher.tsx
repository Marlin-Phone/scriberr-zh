import { Globe } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { localeLabels, useT, type Locale } from "@/lib/i18n";

export function LanguageSwitcher() {
	const { locale, setLocale, t } = useT();

	return (
		<DropdownMenu>
			<DropdownMenuTrigger asChild>
				<Button
					variant="ghost"
					size="icon"
					className="h-8 w-8 sm:h-10 sm:w-10 hover:bg-[var(--secondary)] rounded-[var(--radius-btn)] cursor-pointer text-[var(--text-secondary)]"
					aria-label={t("common.language")}
					title={t("common.language")}
				>
					<Globe className="h-4 w-4 sm:h-5 sm:w-5" />
				</Button>
			</DropdownMenuTrigger>
			<DropdownMenuContent align="end" className="w-36 glass-card border-[var(--border-subtle)] p-2 rounded-[var(--radius-card)] shadow-[var(--shadow-float)]">
				{(Object.keys(localeLabels) as Locale[]).map((key) => (
					<DropdownMenuItem
						key={key}
						onClick={() => setLocale(key)}
						className="cursor-pointer rounded-[var(--radius-btn)] focus:bg-[var(--secondary)] py-2.5 justify-between"
					>
						<span>{localeLabels[key]}</span>
						{locale === key && <span className="text-[var(--brand-solid)] text-xs">✓</span>}
					</DropdownMenuItem>
				))}
			</DropdownMenuContent>
		</DropdownMenu>
	);
}
