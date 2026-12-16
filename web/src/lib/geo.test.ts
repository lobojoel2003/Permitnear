import { describe, expect, it } from 'vitest';
import { bounds, circleRing } from './geo.ts';

describe('circleRing', () => {
	it('closes the ring and has the right radius', () => {
		const ring = circleRing(-87.47, 41.65, 1609.344);
		expect(ring[0][0]).toBeCloseTo(ring.at(-1)![0], 9);
		const [[, south], [, north]] = bounds(ring);
		// one mile is about 0.01447 degrees of latitude
		expect(north - 41.65).toBeCloseTo(0.01447, 4);
		expect(41.65 - south).toBeCloseTo(0.01447, 4);
	});
});
