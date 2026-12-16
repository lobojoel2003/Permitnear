import { defineConfig, devices } from '@playwright/test';

const port = 4173;
const databaseUrl =
	process.env.DATABASE_URL ?? 'postgresql://permitnear:permitnear@localhost:5432/permitnear_e2e';

export default defineConfig({
	testDir: 'tests/e2e',
	testMatch: '**/*.e2e.ts',
	fullyParallel: false,
	retries: process.env.CI ? 1 : 0,
	reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
	use: {
		baseURL: `http://localhost:${port}`,
		trace: 'off',
		screenshot: 'only-on-failure'
	},
	projects: [
		{ name: 'desktop', use: { ...devices['Desktop Chrome'] } },
		{ name: 'mobile', use: { ...devices['Pixel 7'] }, grep: /@mobile/ }
	],
	webServer: {
		command: 'npm run build && node build',
		port,
		reuseExistingServer: !process.env.CI,
		timeout: 180_000,
		env: {
			PORT: String(port),
			ORIGIN: `http://localhost:${port}`,
			PUBLIC_SITE_URL: `http://localhost:${port}`,
			DATABASE_URL: databaseUrl,
			PERMITNEAR_BUILD: process.env.PERMITNEAR_BUILD ?? 'e2e'
		}
	}
});
