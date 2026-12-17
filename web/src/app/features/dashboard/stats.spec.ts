import { betaCdf, betaQuantile, credibleInterval, nextPasses, probAboveTarget, validRunNeeded } from './stats';

describe('betaCdf', () => {
  it('is the identity for the uniform Beta(1, 1)', () => {
    expect(betaCdf(0.3, 1, 1)).toBeCloseTo(0.3, 10);
    expect(betaCdf(0, 1, 1)).toBe(0);
    expect(betaCdf(1, 1, 1)).toBe(1);
  });

  it('matches closed forms for Beta(3, 4)', () => {
    // I_x(3,4) = sum_{j=3..6} C(6,j) x^j (1-x)^(6-j)
    expect(betaCdf(0.5, 3, 4)).toBeCloseTo(42 / 64, 9);
    expect(betaCdf(0.8, 3, 4)).toBeCloseTo(0.98304, 9);
  });

  it('is symmetric: I_x(a, b) = 1 - I_(1-x)(b, a)', () => {
    expect(betaCdf(0.27, 5, 2)).toBeCloseTo(1 - betaCdf(0.73, 2, 5), 10);
  });
});

describe('betaQuantile', () => {
  it('inverts the CDF', () => {
    for (const q of [0.025, 0.5, 0.975]) {
      expect(betaCdf(betaQuantile(q, 3, 4), 3, 4)).toBeCloseTo(q, 8);
    }
  });
});

describe('credibleInterval', () => {
  it('covers 0-100 % with no data at all', () => {
    const ci = credibleInterval(0, 0);
    expect(ci.lo).toBeCloseTo(2.5, 5);
    expect(ci.hi).toBeCloseTo(97.5, 5);
  });

  it('contains the observed rate and narrows as evidence accumulates', () => {
    const small = credibleInterval(2, 5);
    const large = credibleInterval(40, 100);
    expect(small.lo).toBeLessThan(40);
    expect(small.hi).toBeGreaterThan(40);
    expect(large.hi - large.lo).toBeLessThan(small.hi - small.lo);
  });

  it('stays inside 0-100 % at the extremes', () => {
    const none = credibleInterval(0, 10);
    const all = credibleInterval(10, 10);
    expect(none.lo).toBeGreaterThanOrEqual(0);
    expect(all.hi).toBeLessThanOrEqual(100);
    expect(all.hi).toBeGreaterThan(95);
  });
});

describe('probAboveTarget', () => {
  it('is the exact posterior tail: 2 valid of 5 gives about 1.7 %', () => {
    expect(probAboveTarget(2, 5)).toBeCloseTo(1.696, 3);
  });

  it('is 20 % with no data (uniform prior, target 80 %)', () => {
    expect(probAboveTarget(0, 0)).toBeCloseTo(20, 8);
  });

  it('grows with successes', () => {
    expect(probAboveTarget(5, 5)).toBeGreaterThan(probAboveTarget(4, 5));
  });
});

describe('nextPasses', () => {
  it('follows Laplace rule of succession', () => {
    expect(nextPasses(0, 0)).toBe(50);
    expect(nextPasses(2, 5)).toBeCloseTo((3 / 7) * 100, 8);
  });
});

describe('validRunNeeded', () => {
  it('returns the smallest run that reaches 95 % confidence', () => {
    const m = validRunNeeded(2, 5)!;
    expect(m).toBeGreaterThan(0);
    expect(probAboveTarget(2 + m, 5 + m)).toBeGreaterThanOrEqual(95);
    expect(probAboveTarget(2 + m - 1, 5 + m - 1)).toBeLessThan(95);
  });

  it('is zero when already sure, and null when out of reach', () => {
    expect(validRunNeeded(100, 100)).toBe(0);
    expect(validRunNeeded(0, 5000, 10)).toBeNull();
  });
});
