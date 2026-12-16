import { expect, test, type Page } from '@playwright/test';
import { lastMessage, slugFor, sql } from './db.ts';

// 301 Riley Road, East Chicago, IN: next to the United States Gypsum plant in the seed data.
const EAST_CHICAGO = {
	lat: 41.6487,
	lon: -87.461,
	label: '4609 Kennedy Ave, East Chicago, IN, 46312',
	county_fips: '18089'
};

async function pickArea(page: Page) {
	await page.route('**/api/geocode?**', (route) => route.fulfill({ json: EAST_CHICAGO }));
	await page.getByLabel('Home, school or work address').fill('4609 Kennedy Ave, East Chicago, IN');
	await page.getByRole('button', { name: 'Find' }).click();
	await page.getByLabel('2 mi', { exact: true }).check();
	await expect(page.getByText(/Watching 2 mi around/)).toBeVisible();
}

test.afterAll(async () => {
	await sql.end();
});

test('home page explains the service in English and Spanish @mobile', async ({ page }) => {
	await page.goto('/');
	await expect(page).toHaveTitle(/Permitnear/);
	await expect(page.locator('html')).toHaveAttribute('lang', 'en');
	await expect(page.getByRole('heading', { level: 1 })).toHaveText(
		'Know before the permit is final.'
	);
	await expect(page.getByText('Now covering')).toBeVisible();

	await page.getByRole('link', { name: 'Ver esta página en español' }).click();
	await expect(page).toHaveURL(/\/es$/);
	await expect(page.locator('html')).toHaveAttribute('lang', 'es');
	await expect(page.getByRole('heading', { level: 1 })).toHaveText(
		'Entérese antes de que el permiso sea final.'
	);
});

test('finds open permits near an address', async ({ page }) => {
	await page.goto('/');
	await pickArea(page);
	const nearby = page.getByRole('region', { name: 'Open permits in this area' });
	await expect(
		nearby.getByRole('link', {
			name: 'United States Gypsum Company wants to change its air permit'
		})
	).toBeVisible();
});

test('email sign-up needs confirmation, then can be managed and stopped', async ({ page }) => {
	const email = `e2e-${Date.now()}@example.org`;
	await page.goto('/');
	await pickArea(page);
	await page.getByLabel('Email address').fill(email);
	await page.getByLabel('Name this area (optional)').fill('Home');
	await page.getByRole('button', { name: 'Send me alerts' }).click();
	await expect(page.getByText(/Check your email/)).toBeVisible();

	const message = await lastMessage(email);
	expect(message.subject).toBe('Confirm your Permitnear alerts');
	const link = /http:\/\/localhost:\d+(\/confirm\/[\w-]+)/.exec(message.body_text)?.[1];
	expect(link).toBeTruthy();

	await page.goto(link!);
	await expect(page.getByText('You are all set.')).toBeVisible();
	await expect(page.getByText('Home', { exact: true })).toBeVisible();
	await expect(page.getByText(/United States Gypsum Company/).first()).toBeVisible();

	await page.getByRole('button', { name: 'Stop all alerts' }).click();
	await expect(page.getByText('You will not get any more alerts.')).toBeVisible();
});

test('text-message sign-up is confirmed with a code', async ({ page }) => {
	const phone = `219555${String(Date.now()).slice(-4)}`;
	await page.goto('/es');
	await page.route('**/api/geocode?**', (route) => route.fulfill({ json: EAST_CHICAGO }));
	await page.getByLabel('Dirección de su casa, escuela o trabajo').fill('4609 Kennedy Ave');
	await page.getByRole('button', { name: 'Buscar' }).click();
	await expect(page.getByText(/Vigilando/)).toBeVisible();
	await page.getByLabel(/Mensaje de texto/).check();
	await page.getByLabel('Número de celular (EE. UU.)').fill(phone);
	await page.getByRole('checkbox').check();
	await page.getByRole('button', { name: 'Mándenme alertas' }).click();
	await expect(page).toHaveURL(/\/es\/verify\//);
	await expect(page.getByText(`(•••) •••-${phone.slice(-4)}`)).toBeVisible();

	const sms = await lastMessage(`+1${phone}`);
	expect(sms.body_text).toMatch(/^Código de Permitnear: \d{6}\./);
	const code = /(\d{6})/.exec(sms.body_text)![1];

	await page
		.getByLabel('Código del mensaje de texto')
		.fill(code === '000000' ? '111111' : '000000');
	await page.getByRole('button', { name: 'Confirmar' }).click();
	await expect(page.getByText('Ese código no es correcto o ya venció.')).toBeVisible();

	await page.getByLabel('Código del mensaje de texto').fill(code);
	await page.getByRole('button', { name: 'Confirmar' }).click();
	await expect(page.getByText(/Listo\. Le avisaremos/)).toBeVisible();
});

test('a permit page explains the notice in plain words @mobile', async ({ page }) => {
	const errors: string[] = [];
	page.on('console', (message) => {
		if (message.type() === 'error') errors.push(message.text());
	});
	page.on('pageerror', (error) => errors.push(error.message));
	const slug = await slugFor('United States Gypsum Company');
	await page.goto(`/permits/${slug}`);
	await expect(page.getByRole('heading', { level: 1 })).toHaveText(
		'United States Gypsum Company wants to change its air permit'
	);
	await expect(page.getByRole('heading', { name: 'Comments due' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Title V operating permit' })).toBeVisible();
	await expect(page.getByRole('heading', { name: /Nitrogen oxides/ })).toBeVisible();
	await expect(page.getByText(/people live within a mile/)).toBeVisible();
	await expect(page.getByRole('region', { name: /Map of the facility/ })).toBeVisible();
	// The map's web worker must load from the production bundle (it draws the 1-mile ring).
	await expect(page.locator('.maplibregl-canvas')).toBeVisible();
	await page.waitForTimeout(1500);
	expect(errors.filter((e) => !/tile\.openstreetmap\.org|Failed to load resource/.test(e))).toEqual(
		[]
	);

	await page.goto(`/es/permits/${slug}`);
	await expect(page.getByRole('heading', { level: 1 })).toHaveText(
		'United States Gypsum Company quiere cambiar su permiso de aire'
	);
	await expect(page.getByRole('heading', { name: /Óxidos de nitrógeno/ })).toBeVisible();
});

test('the letter helper drafts a comment and a hearing request', async ({ page }) => {
	const slug = await slugFor('United States Gypsum Company');
	await page.goto(`/permits/${slug}`);
	await page.getByRole('link', { name: /Write a comment/ }).click();
	await page.getByLabel('Your name').fill('Maria Lopez');
	await page.getByLabel('I work nearby').check();
	const preview = page.locator('pre');
	await expect(preview).toContainText('My name is Maria Lopez.');
	await expect(preview).toContainText('I work near the facility.');
	await expect(preview).toContainText('Nitrogen oxides');

	await page.getByLabel('A request for a public hearing').check();
	await expect(page.getByText(/^Request for a public hearing:/)).toBeVisible();
	await page.getByLabel('Letter language').selectOption('es');
	await expect(preview).toContainText('Me llamo Maria Lopez.');
});

test('lists and filters notices, and serves the public API', async ({ page, request }) => {
	await page.goto('/permits?state=LA');
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('Air permit notices');
	await expect(page.locator('article').first()).toContainText(', LA');

	const api = await request.get('/api/notices?state=IN');
	expect(api.ok()).toBe(true);
	const geo = (await api.json()) as { type: string; features: { properties: { state: string } }[] };
	expect(geo.type).toBe('FeatureCollection');
	expect(geo.features.length).toBeGreaterThan(0);
	expect(geo.features.every((f) => f.properties.state === 'IN')).toBe(true);

	const health = await request.get('/api/health');
	expect(await health.json()).toMatchObject({ status: 'ok', database: 'ok', build: 'e2e' });
});

test('unknown pages return 404', async ({ page }) => {
	const response = await page.goto('/permits/does-not-exist');
	expect(response?.status()).toBe(404);
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('We could not find that page.');
});
