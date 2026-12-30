import { Component, Input } from '@angular/core';
import { TemporalPoint } from '../../services/dashboard.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';

export interface Slice {
  readonly kind: 'valid' | 'warning' | 'invalid' | 'incomplete';
  readonly labelKey: string;
  readonly count: number;
  /** Share of the ring and where it starts, both on a 0-100 circumference. */
  readonly share: number;
  readonly start: number;
}

/**
 * How all the verifications came out, as a ring with a count per verdict. The figure has the same
 * shape with one verification or a thousand.
 */
@Component({
  selector: 'app-success-rate-chart',
  standalone: true,
  imports: [TranslatePipe],
  templateUrl: './success-rate-chart.component.html',
  styleUrl: './success-rate-chart.component.scss',
})
export class SuccessRateChartComponent {
  @Input() set data(days: TemporalPoint[]) {
    const sum = (pick: (d: TemporalPoint) => number | undefined): number =>
      days.reduce((acc, d) => acc + (pick(d) ?? 0), 0);
    const counts = [
      { kind: 'valid', labelKey: 'verdict.VALID', count: sum((d) => d.valid) },
      { kind: 'warning', labelKey: 'verdict.VALID_WITH_WARNINGS', count: sum((d) => d.with_warnings) },
      { kind: 'invalid', labelKey: 'verdict.INVALID', count: sum((d) => d.invalid) },
      { kind: 'incomplete', labelKey: 'verdict.INCOMPLETE', count: sum((d) => d.incomplete) },
    ] as const;
    this.total = counts.reduce((acc, c) => acc + c.count, 0);
    let start = 0;
    this.slices = counts.map((c) => {
      const share = this.total ? (c.count / this.total) * 100 : 0;
      const slice = { ...c, share, start };
      start += share;
      return slice;
    });
  }

  @Input() loading = false;
  @Input() error: string | null = null;

  slices: Slice[] = [];
  total = 0;
}
