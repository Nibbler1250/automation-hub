export interface Theme {
	name: string;
	label: string;
	vars: Record<string, string>;
}

export const themes: Theme[] = [
	{
		name: 'midnight',
		label: 'Midnight',
		vars: {
			'--bg-primary': '#0f1117',
			'--bg-surface': '#161b22',
			'--bg-panel': '#0d1117',
			'--bg-selected': '#1c2128',
			'--border': '#30363d',
			'--border-active': '#58a6ff',
			'--text-primary': '#e0e0e0',
			'--text-muted': '#8b949e',
			'--text-accent': '#58a6ff',
			'--status-ok': '#3fb950',
			'--status-warn': '#d29922',
			'--status-error': '#f85149',
		},
	},
	{
		name: 'nord',
		label: 'Nord',
		vars: {
			'--bg-primary': '#2e3440',
			'--bg-surface': '#3b4252',
			'--bg-panel': '#2e3440',
			'--bg-selected': '#434c5e',
			'--border': '#4c566a',
			'--border-active': '#88c0d0',
			'--text-primary': '#eceff4',
			'--text-muted': '#d8dee9',
			'--text-accent': '#88c0d0',
			'--status-ok': '#a3be8c',
			'--status-warn': '#ebcb8b',
			'--status-error': '#bf616a',
		},
	},
	{
		name: 'light',
		label: 'Light',
		vars: {
			'--bg-primary': '#ffffff',
			'--bg-surface': '#f6f8fa',
			'--bg-panel': '#f0f2f5',
			'--bg-selected': '#e8ecf0',
			'--border': '#d0d7de',
			'--border-active': '#0969da',
			'--text-primary': '#1f2328',
			'--text-muted': '#656d76',
			'--text-accent': '#0969da',
			'--status-ok': '#1a7f37',
			'--status-warn': '#9a6700',
			'--status-error': '#cf222e',
		},
	},
];

export function applyTheme(themeName: string) {
	const theme = themes.find((t) => t.name === themeName);
	if (!theme) return;
	const root = document.documentElement;
	for (const [key, value] of Object.entries(theme.vars)) {
		root.style.setProperty(key, value);
	}
	localStorage.setItem('theme', themeName);
}

export function loadSavedTheme(): string {
	const saved = localStorage.getItem('theme') || 'midnight';
	applyTheme(saved);
	return saved;
}
