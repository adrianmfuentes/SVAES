import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { SuccessRateChartComponent } from './success-rate-chart.component';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TemporalPoint } from '../../services/dashboard.service';

const tsMock = {
  translateInstant: vi.fn((key: string, params?: Record<string, string | number>) =>
    params ? `${key}:${JSON.stringify(params)}` : key,
  ),
  currentLang: 'es',
  lang$: of('es'),
};

const day = (date: string, valid: number, with_warnings: number, invalid: number): TemporalPoint => ({
  date,
  valid,
  with_warnings,
  invalid,
});

describe('SuccessRateChartComponent', () => {
  let component: SuccessRateChartComponent;

  beforeEach(() => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [{ provide: TranslationService, useValue: tsMock }] });
    component = TestBed.createComponent(SuccessRateChartComponent).componentInstance;
  });

  const load = (data: TemporalPoint[]) => {
    component.data = data;
    component.ngOnChanges();
    return component.points;
  };

  it('has no points without data', () => {
    expect(load([])).toEqual([]);
    expect(component.current).toBeNull();
    expect(component.maxN).toBe(0);
  });

  it('accumulates counts and the pass rate day after day', () => {
    const pts = load([day('2026-11-01', 1, 0, 0), day('2026-11-02', 0, 1, 1), day('2026-11-03', 2, 0, 0)]);
    expect(pts.map((p) => p.cumN)).toEqual([1, 3, 5]);
    expect(pts.map((p) => p.cumValid)).toEqual([1, 1, 3]);
    expect(pts.map((p) => p.rate)).toEqual([100, 33.3, 60]);
  });

  it('counts incomplete verifications as not passed', () => {
    const [pt] = load([{ ...day('2026-11-01', 1, 0, 0), incomplete: 1 }]);
    expect([pt.n, pt.incomplete, pt.rate]).toEqual([2, 1, 50]);
  });

  it('attaches a credible interval that narrows as evidence accumulates', () => {
    const pts = load([day('2026-11-01', 1, 0, 0), day('2026-11-02', 4, 0, 5)]);
    const width = (i: number) => pts[i].hi - pts[i].lo;
    expect(pts[0].hi).toBeGreaterThan(95);
    expect(pts[0].lo).toBeGreaterThan(0);
    expect(width(1)).toBeLessThan(width(0));
    expect(pts[1].lo).toBeLessThan(pts[1].rate);
    expect(pts[1].hi).toBeGreaterThan(pts[1].rate);
  });

  it('adds the probability of clearing the target, growing with unbroken passes', () => {
    const pts = load([day('2026-11-01', 1, 0, 0), day('2026-11-02', 1, 0, 0), day('2026-11-03', 1, 0, 0)]);
    expect(pts[0].prob).toBeGreaterThan(20);
    expect(pts[2].prob).toBeGreaterThan(pts[1].prob);
    expect(pts[1].prob).toBeGreaterThan(pts[0].prob);
  });

  it('sorts by date and places days on a calendar scale, not evenly', () => {
    const pts = load([day('2026-11-10', 1, 0, 0), day('2026-11-01', 1, 0, 0), day('2026-11-02', 1, 0, 0)]);
    expect(pts.map((p) => p.date)).toEqual(['2026-11-01', '2026-11-02', '2026-11-10']);
    expect(pts[0].x).toBe(5);
    expect(pts[2].x).toBe(95);
    expect(pts[1].x).toBeCloseTo(5 + 90 / 9, 5);
  });

  it('centres a single day', () => {
    expect(load([day('2026-11-01', 1, 0, 0)])[0].x).toBe(50);
  });

  it('drops date labels that would overlap and always labels the last day', () => {
    const pts = load([
      day('2026-11-01', 1, 0, 0),
      day('2026-11-02', 1, 0, 0),
      day('2026-11-03', 1, 0, 0),
      day('2026-11-30', 1, 0, 0),
    ]);
    expect(pts[0].label).toBe('11-01');
    expect(pts[1].label).toBe('');
    expect(pts[3].label).toBe('11-30');
  });

  it('scales the bottom panel to the largest day and the cursor starts on the latest', () => {
    load([day('2026-11-01', 1, 0, 0), day('2026-11-02', 2, 1, 2)]);
    expect(component.maxN).toBe(5);
    expect(component.current?.date).toBe('2026-11-02');
  });

  it('describes each day in words for assistive technology', () => {
    const [p] = load([day('2026-11-01', 1, 0, 1)]);
    expect(p.summary).toContain('dashboard.chart_readout');
    expect(p.summary).toContain('"date":"2026-11-01"');
    expect(p.summary).toContain('"total":2');
    expect(p.summary).toContain('"prob"');
  });

  it('moves between days with the arrow keys, clamped at both ends', () => {
    load([day('2026-11-01', 1, 0, 0), day('2026-11-02', 1, 0, 0), day('2026-11-03', 1, 0, 0)]);
    const key = (k: string) => component.onKeydown(new KeyboardEvent('keydown', { key: k }));
    key('ArrowRight');
    expect(component.active).toBe(2);
    key('Home');
    expect(component.active).toBe(0);
    key('ArrowLeft');
    expect(component.active).toBe(0);
    key('End');
    expect(component.active).toBe(2);
  });

  it('spans the calendar days between the first and last day', () => {
    load([day('2026-11-01', 1, 0, 0), day('2026-11-10', 1, 0, 0)]);
    expect(component.spanDays).toBe(10);
  });
});
