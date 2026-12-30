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

  it('describes each day with its counts by verdict', () => {
    const [point] = load([day('2026-11-01', 2, 0, 1)]);
    expect(point.n).toBe(3);
    expect(point.summary).toContain('"valid":2');
    expect(point.summary).toContain('"invalid":1');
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
});
