/**
 * Bayesian estimates for a pass rate. A pass rate is a proportion: k valid out of n verifications.
 * With a uniform prior, Beta(1, 1), the posterior is Beta(1 + k, 1 + n - k). It is exact for any n,
 * including n = 0, where it simply says "anywhere from 0 to 100 %". Nothing here relies on a large
 * sample: a small n just gives a wide interval and probabilities that stay far from 0 or 1.
 */

/** Target the pass rate has to clear, as a fraction: the app's "Bueno" threshold. */
export const TARGET = 0.8;
/** Confidence wanted before calling the target met. */
export const CONFIDENCE = 0.95;

function lgamma(x: number): number {
  const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
  let y = x;
  let t = x + 5.5;
  t -= (x + 0.5) * Math.log(t);
  let s = 1.000000000190015;
  for (const ci of c) s += ci / ++y;
  return -t + Math.log((2.5066282746310005 * s) / x);
}

/** Continued fraction for the incomplete beta function (Lentz's method). */
function betacf(a: number, b: number, x: number): number {
  const TINY = 1e-300;
  const qab = a + b;
  const qap = a + 1;
  const qam = a - 1;
  let c = 1;
  let d = 1 - (qab * x) / qap;
  if (Math.abs(d) < TINY) d = TINY;
  d = 1 / d;
  let h = d;
  for (let m = 1; m <= 300; m++) {
    const m2 = 2 * m;
    let aa = (m * (b - m) * x) / ((qam + m2) * (a + m2));
    d = 1 + aa * d;
    if (Math.abs(d) < TINY) d = TINY;
    c = 1 + aa / c;
    if (Math.abs(c) < TINY) c = TINY;
    d = 1 / d;
    h *= d * c;
    aa = (-(a + m) * (qab + m) * x) / ((a + m2) * (qap + m2));
    d = 1 + aa * d;
    if (Math.abs(d) < TINY) d = TINY;
    c = 1 + aa / c;
    if (Math.abs(c) < TINY) c = TINY;
    d = 1 / d;
    const del = d * c;
    h *= del;
    if (Math.abs(del - 1) < 3e-12) break;
  }
  return h;
}

/** Cumulative distribution of Beta(a, b) at x. */
export function betaCdf(x: number, a: number, b: number): number {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const bt = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log(1 - x));
  return x < (a + 1) / (a + b + 2) ? (bt * betacf(a, b, x)) / a : 1 - (bt * betacf(b, a, 1 - x)) / b;
}

/** Quantile of Beta(a, b), by bisection on the CDF. */
export function betaQuantile(q: number, a: number, b: number): number {
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (betaCdf(mid, a, b) < q) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

/** Equal-tailed 95 % credible interval for the true pass rate, in percent. */
export function credibleInterval(k: number, n: number): { lo: number; hi: number } {
  const a = 1 + k;
  const b = 1 + n - k;
  return { lo: betaQuantile(0.025, a, b) * 100, hi: betaQuantile(0.975, a, b) * 100 };
}

/** Probability, in percent, that the true pass rate is at or above the target. */
export function probAboveTarget(k: number, n: number, target = TARGET): number {
  return (1 - betaCdf(target, 1 + k, 1 + n - k)) * 100;
}

/** Probability, in percent, that the next verification passes (Laplace's rule of succession). */
export function nextPasses(k: number, n: number): number {
  return ((k + 1) / (n + 2)) * 100;
}

/**
 * How many further valid verifications in a row would make the target met with the wanted
 * confidence. Zero when it already is; null if it would take more than the cap.
 */
export function validRunNeeded(k: number, n: number, cap = 1000): number | null {
  for (let m = 0; m <= cap; m++) {
    if (probAboveTarget(k + m, n + m) >= CONFIDENCE * 100) return m;
  }
  return null;
}
