import { defineEnvVars } from '@sveltejs/kit/env';

const optional = (value: string | undefined) => value?.trim() ?? '';

/**
 * Environment variables, read at runtime (not baked into the build).
 * See `.env.example` at the repository root.
 */
export const variables = defineEnvVars({
	DATABASE_URL: {
		description: 'Postgres connection string (PostGIS database shared with the pipeline).',
		schema: optional
	},
	DATABASE_POOL_SIZE: {
		description: 'Maximum database connections for this web process.',
		schema: (value) => {
			const size = Number(value ?? 10);
			if (!Number.isInteger(size) || size < 1) throw new Error('must be a positive integer');
			return size;
		}
	},
	PUBLIC_SITE_URL: {
		description:
			'Public URL of the site, used in confirmation links (e.g. https://permitnear.org).',
		schema: (value) => optional(value).replace(/\/$/, '')
	},
	CENSUS_GEOCODER_URL: {
		description: 'U.S. Census Bureau geocoder base URL.',
		schema: (value) => optional(value) || 'https://geocoding.geo.census.gov/geocoder'
	},
	TWILIO_AUTH_TOKEN: {
		description: 'Twilio auth token, used to verify inbound SMS webhooks (STOP/HELP).',
		schema: optional
	},
	PERMITNEAR_BUILD: {
		description: 'CI build number shown in the footer and /api/health.',
		schema: (value) => optional(value) || 'dev'
	},
	PUBLIC_REPO_URL: {
		description: 'Link to the source code shown in the footer (AGPL section 13).',
		schema: (value) => optional(value) || 'https://github.com/lobojoel2003/Permitnear'
	},
	PUBLIC_MAP_TILES: {
		public: true,
		description: 'Raster tile URL template for the base map.',
		schema: (value) => optional(value) || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
	},
	PUBLIC_MAP_ATTRIBUTION: {
		public: true,
		description: 'Attribution HTML for the base map tiles.',
		schema: (value) =>
			optional(value) ||
			'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
	},
	PUBLIC_MAP_STYLE_URL: {
		public: true,
		description: 'Optional MapLibre style JSON URL; replaces the raster tiles when set.',
		schema: optional
	}
});
