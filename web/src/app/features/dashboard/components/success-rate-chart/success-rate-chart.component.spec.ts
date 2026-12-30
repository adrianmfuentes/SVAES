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

  it('adds up every day by verdict and shares the ring between them', () => {
    component.data = [day('2026-11-01', 2, 0, 0), day('2026-11-02', 1, 0, 1)];
    expect(component.total).toBe(4);
    expect(component.slices.map((s) => s.count)).toEqual([3, 0, 1, 0]);
    expect(component.slices[2]).toMatchObject({ share: 25, start: 75 });
  });

  it('has nothing to share when there are no verifications', () => {
    component.data = [];
    expect(component.total).toBe(0);
  });
});
