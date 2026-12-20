import { Component, ElementRef, Input, OnChanges, inject } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { TemporalPoint } from '../../services/dashboard.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { credibleInterval, probAboveTarget } from '../../stats';

export interface ChartPoint {
  readonly date: string;
  /** Verifications that day, split by verdict. */
  readonly n: number;
  readonly valid: number;
  readonly warnings: number;
  readonly invalid: number;
  readonly incomplete: number;
  /** Verifications and valid ones accumulated up to and including this day. */
  readonly cumN: number;
  readonly cumValid: number;
  /** Observed cumulative pass rate and its 95 % credible interval, in percent. */
  readonly rate: number;
  readonly lo: number;
  readonly hi: number;
  /** Probability, in percent, that the true rate is at or above the target. */
  readonly prob: number;
  /** Horizontal position in percent, proportional to the calendar date. */
  readonly x: number;
  readonly label: string;
  readonly summary: string;
}

/** Plot margins, in percent of the width, so the first and last marks are not cut off. */
const X_MIN = 5;
const X_MAX = 95;
/** Minimum horizontal gap between two date labels, in percent. */
const LABEL_GAP = 14;

const DAY = 86_400_000;
const round1 = (n: number): number => Math.round(n * 10) / 10;

/**
 * Pass rate over time, drawn the way a statistician would report it. Each day is a handful of
 * verifications, so a daily percentage would swing between 0 and 100 on one sample. Instead the top
 * panel shows the cumulative pass rate with its 95 % Bayesian credible interval, which is valid for
 * any sample size and narrows as evidence accumulates. The middle panel shows the probability that
 * the true rate clears the 80 % target, the quantity the decision actually depends on. The bottom
 * panel shows the sample size behind both, verifications per day split by verdict, on the same calendar-scaled axis (days with no
 * verifications leave a visible gap instead of being squeezed out).
 */
@Component({
  selector: 'app-success-rate-chart',
  standalone: true,
  imports: [DecimalPipe, TranslatePipe],
  templateUrl: './success-rate-chart.component.html',
  styleUrl: './success-rate-chart.component.scss',
})
export class SuccessRateChartComponent implements OnChanges {
  private readonly ts = inject(TranslationService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  @Input() data: TemporalPoint[] = [];
  @Input() loading = false;
  @Input() error: string | null = null;

  points: ChartPoint[] = [];
  /** Largest daily sample, the scale of the bottom panel. */
  maxN = 0;
  /** Index of the point whose figures the readout shows; the latest by default. */
  active = 0;
  /** Polyline through the cumulative rates, in the 0-100 box of the top panel. */
  line = '';

  readonly thresholds = [0, 50, 80, 100] as const;
  readonly probTicks = [0, 50, 95] as const;
  /** Probability line through the middle panel. */
  probLine = '';

  ngOnChanges(): void {
    const days = [...this.data].sort((a, b) => a.date.localeCompare(b.date));
    const times = days.map((d) => Date.parse(d.date + 'T00:00:00Z'));
    const t0 = times[0] ?? 0;
    const span = (times.at(-1) ?? 0) - t0;

    let cumN = 0;
    let cumValid = 0;
    let lastLabelX = -Infinity;
    this.points = days.map((d, i) => {
      const incomplete = d.incomplete ?? 0;
      const n = d.valid + d.with_warnings + d.invalid + incomplete;
      cumN += n;
      cumValid += d.valid;
      const ci = credibleInterval(cumValid, cumN);
      const rate = cumN ? (cumValid / cumN) * 100 : 0;
      const x = span > 0 ? X_MIN + ((times[i] - t0) / span) * (X_MAX - X_MIN) : 50;
      const showLabel = x - lastLabelX >= LABEL_GAP || i === 0;
      if (showLabel) lastLabelX = x;
      return {
        date: d.date,
        n,
        valid: d.valid,
        warnings: d.with_warnings,
        invalid: d.invalid,
        incomplete,
        cumN,
        cumValid,
        rate: round1(rate),
        lo: round1(ci.lo),
        hi: round1(ci.hi),
        prob: round1(probAboveTarget(cumValid, cumN)),
        x,
        label: showLabel ? d.date.slice(5) : '',
        summary: '',
      };
    });
    // The final date is always labelled; drop the previous label if it would collide with it.
    const last = this.points.at(-1);
    if (last && !last.label) {
      const prev = [...this.points].reverse().find((p) => p.label);
      const collides = prev && last.x - prev.x < LABEL_GAP;
      this.points = this.points.map((p) => {
        if (p === last) return { ...p, label: p.date.slice(5) };
        if (collides && p === prev) return { ...p, label: '' };
        return p;
      });
    }
    this.points = this.points.map((p) => ({ ...p, summary: this.summarise(p) }));
    this.probLine = this.points.map((p) => `${p.x},${100 - p.prob}`).join(' ');
    this.maxN = Math.max(0, ...this.points.map((p) => p.n));
    this.line = this.points.map((p) => `${p.x},${100 - p.rate}`).join(' ');
    this.active = Math.max(0, this.points.length - 1);
  }

  /** Calendar days between the first and last verification, for the header. */
  get spanDays(): number {
    if (this.points.length < 2) return 1;
    const a = Date.parse(this.points[0].date + 'T00:00:00Z');
    const b = Date.parse(this.points[this.points.length - 1].date + 'T00:00:00Z');
    return Math.round((b - a) / DAY) + 1;
  }

  get current(): ChartPoint | null {
    return this.points[this.active] ?? null;
  }

  select(i: number): void {
    this.active = i;
  }

  /** Arrow keys move between days; only the active day is in the tab order. */
  onKeydown(event: KeyboardEvent): void {
    const last = this.points.length - 1;
    const next =
      event.key === 'ArrowRight' ? Math.min(last, this.active + 1)
      : event.key === 'ArrowLeft' ? Math.max(0, this.active - 1)
      : event.key === 'Home' ? 0
      : event.key === 'End' ? last
      : -1;
    if (next < 0) return;
    event.preventDefault();
    this.active = next;
    this.host.nativeElement.querySelectorAll<HTMLButtonElement>('.hit')[next]?.focus();
  }

  private summarise(p: ChartPoint): string {
    const t = (key: string, params?: Record<string, string | number>): string => this.ts.translateInstant(key, params);
    return t('dashboard.chart_readout', {
      date: p.date,
      n: p.n,
      total: p.cumN,
      rate: p.rate,
      lo: p.lo,
      hi: p.hi,
      prob: p.prob,
    });
  }
}
