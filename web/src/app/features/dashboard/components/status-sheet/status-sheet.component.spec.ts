import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { StatusSheetComponent, passStats, passZone } from './status-sheet.component';
import { DashboardMetrics } from '../../services/dashboard.service';
import { TranslationService } from '../../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const metrics = (patch: Partial<DashboardMetrics> = {}): DashboardMetrics => ({
  total_releases: 7,
  valid_releases: 2,
  invalid_releases: 2,
  pending_releases: 3,
  total_verifications: 5,
  pass_rate: 40,
  temporal_data: [],
  top_failed_rules: [],
  ...patch,
});

describe('passZone', () => {
  it('uses the 50 and 80 thresholds', () => {
    expect(passZone(100)).toBe('good');
    expect(passZone(80)).toBe('good');
    expect(passZone(79.9)).toBe('fair');
    expect(passZone(50)).toBe('fair');
    expect(passZone(49.9)).toBe('poor');
    expect(passZone(0)).toBe('poor');
  });
});

describe('StatusSheetComponent', () => {
  let component: StatusSheetComponent;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [{ provide: TranslationService, useValue: tsMock }] });
    component = TestBed.createComponent(StatusSheetComponent).componentInstance;
  });

  it('clamps the rate to the scale and reports its zone', () => {
    component.metrics = metrics({ pass_rate: 140 });
    expect(component.rate).toBe(100);
    expect(component.zone).toBe('good');
    component.metrics = metrics({ pass_rate: -5 });
    expect(component.rate).toBe(0);
    expect(component.zone).toBe('poor');
  });

  it('keeps the value label inside the scale near either end', () => {
    component.metrics = metrics({ pass_rate: 3 });
    expect(component.labelAlign).toBe('start');
    component.metrics = metrics({ pass_rate: 97 });
    expect(component.labelAlign).toBe('end');
    component.metrics = metrics({ pass_rate: 40 });
    expect(component.labelAlign).toBe('mid');
  });

  it('orders segments from blocking to ready and adds a remainder only when there is one', () => {
    component.metrics = metrics();
    expect(component.segments.map((s) => [s.kind, s.count])).toEqual([
      ['invalid', 2],
      ['pending', 3],
      ['valid', 2],
    ]);

    component.metrics = metrics({ total_releases: 10 });
    expect(component.segments.at(-1)).toMatchObject({ kind: 'other', count: 3 });
  });

  it('draws one tick per release until there are too many to read', () => {
    component.metrics = metrics({ total_releases: 8 });
    expect(component.ticks).toBe(8);
    component.metrics = metrics({ total_releases: 41 });
    expect(component.ticks).toBeNull();
    component.metrics = metrics({ total_releases: 0 });
    expect(component.ticks).toBeNull();
  });

  it('renders the figures as text for assistive technology', () => {
    component.metrics = metrics();
    const fixture = TestBed.createComponent(StatusSheetComponent);
    fixture.componentInstance.metrics = metrics();
    fixture.detectChanges();
    const host = fixture.nativeElement as HTMLElement;
    expect(host.querySelectorAll('.legend__item')).toHaveLength(4);
    expect(host.querySelector('.sr-only')?.textContent).toContain('40');
    expect(host.querySelector('.gauge')?.getAttribute('aria-hidden')).toBe('true');
  });

  it('shows the error instead of the figures', () => {
    const fixture = TestBed.createComponent(StatusSheetComponent);
    fixture.componentInstance.error = 'boom';
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role=alert]')?.textContent).toContain('boom');
  });
});

describe('passStats', () => {
  it('derives the counts from the rate and total, clamped to the sample', () => {
    expect(passStats(metrics({ pass_rate: 40, total_verifications: 5 }))).toMatchObject({ k: 2, n: 5 });
    expect(passStats(metrics({ pass_rate: 140, total_verifications: 5 })).k).toBe(5);
  });

  it('works with no verifications at all', () => {
    const s = passStats(metrics({ pass_rate: 0, total_verifications: 0 }));
    expect(s.ci.lo).toBeCloseTo(2.5, 3);
    expect(s.ci.hi).toBeCloseTo(97.5, 3);
    expect(s.next).toBe(50);
    expect(s.prob).toBeCloseTo(20, 5);
  });

  it('reports the interval, probability and run needed for 2 of 5', () => {
    const s = passStats(metrics());
    expect(s.ci.lo).toBeLessThan(40);
    expect(s.ci.hi).toBeGreaterThan(40);
    expect(s.prob).toBeCloseTo(1.7, 1);
    expect(s.next).toBeCloseTo(42.9, 1);
    expect(s.needed).toBeGreaterThan(0);
  });
});
