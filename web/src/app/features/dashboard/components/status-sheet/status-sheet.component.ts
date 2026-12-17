import { Component, Input } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { DashboardMetrics } from '../../services/dashboard.service';
import { credibleInterval, nextPasses, probAboveTarget, validRunNeeded } from '../../stats';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';

export type PassZone = 'poor' | 'fair' | 'good';

/** Same thresholds the app has always used for the pass rate: under 50, 50 to 79, 80 and over. */
export function passZone(rate: number): PassZone {
  if (rate >= 80) return 'good';
  if (rate >= 50) return 'fair';
  return 'poor';
}

export interface ReleaseSegment {
  readonly kind: 'invalid' | 'pending' | 'valid' | 'other';
  readonly labelKey: string;
  readonly count: number;
}

export interface PassStats {
  readonly k: number;
  readonly n: number;
  /** Credible 95 % interval for the true pass rate, in percent. */
  readonly ci: { readonly lo: number; readonly hi: number };
  /** Probability, in percent, that the true rate is at or above the target. */
  readonly prob: number;
  /** Probability, in percent, that the next verification passes. */
  readonly next: number;
  /** Valid verifications in a row still needed to be sure of the target; 0 if already; null if out of reach. */
  readonly needed: number | null;
}

/** Bayesian figures behind the pass rate. They hold for any number of verifications, including none. */
export function passStats(m: DashboardMetrics): PassStats {
  const n = m.total_verifications;
  const k = Math.min(n, Math.max(0, Math.round((m.pass_rate / 100) * n)));
  return {
    k,
    n,
    ci: credibleInterval(k, n),
    prob: probAboveTarget(k, n),
    next: nextPasses(k, n),
    needed: validRunNeeded(k, n),
  };
}

/** Above this many releases a tick per release stops being legible. */
const MAX_TICKS = 40;

/**
 * The state of the organisation's releases as two measurements: the pass rate on a scale with its
 * thresholds, and the releases split by verdict on a ruler with one tick per release.
 */
@Component({
  selector: 'app-status-sheet',
  standalone: true,
  imports: [DecimalPipe, TranslatePipe],
  templateUrl: './status-sheet.component.html',
  styleUrl: './status-sheet.component.scss',
})
export class StatusSheetComponent {
  @Input() metrics: DashboardMetrics | null = null;
  @Input() loading = false;
  @Input() error: string | null = null;

  readonly zones = [
    { id: 'poor', width: 50, range: '0–50', labelKey: 'a11y.pass_rate_poor' },
    { id: 'fair', width: 30, range: '50–80', labelKey: 'a11y.pass_rate_fair' },
    { id: 'good', width: 20, range: '80–100', labelKey: 'a11y.pass_rate_good' },
  ] as const;

  get rate(): number {
    return Math.min(100, Math.max(0, this.metrics?.pass_rate ?? 0));
  }

  private statsFor: DashboardMetrics | null = null;
  private statsValue: PassStats | null = null;

  get stats(): PassStats | null {
    if (!this.metrics) return null;
    if (this.statsFor !== this.metrics) {
      this.statsFor = this.metrics;
      this.statsValue = passStats(this.metrics);
    }
    return this.statsValue;
  }

  get zone(): PassZone {
    return passZone(this.rate);
  }

  /** Keeps the value label inside the scale when the marker sits at either end. */
  get labelAlign(): 'start' | 'end' | 'mid' {
    if (this.rate < 8) return 'start';
    if (this.rate > 92) return 'end';
    return 'mid';
  }

  get segments(): ReleaseSegment[] {
    const m = this.metrics;
    if (!m) return [];
    const other = Math.max(0, m.total_releases - m.valid_releases - m.invalid_releases - m.pending_releases);
    const all: ReleaseSegment[] = [
      { kind: 'invalid', labelKey: 'dashboard.release_invalid', count: m.invalid_releases },
      { kind: 'pending', labelKey: 'dashboard.release_pending', count: m.pending_releases },
      { kind: 'valid', labelKey: 'dashboard.release_valid', count: m.valid_releases },
      { kind: 'other', labelKey: 'dashboard.release_other', count: other },
    ];
    return all.filter((s) => s.count > 0 || s.kind !== 'other');
  }

  get ticks(): number | null {
    const total = this.metrics?.total_releases ?? 0;
    return total > 0 && total <= MAX_TICKS ? total : null;
  }
}
