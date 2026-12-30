import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { StatusSheetComponent } from './status-sheet.component';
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

describe('StatusSheetComponent', () => {
  let component: StatusSheetComponent;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [{ provide: TranslationService, useValue: tsMock }] });
    component = TestBed.createComponent(StatusSheetComponent).componentInstance;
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

  it('says how many verifications came out valid', () => {
    component.metrics = metrics();
    expect(component.validVerifications).toBe(2);
  });

  it('shows the error instead of the figures', () => {
    const fixture = TestBed.createComponent(StatusSheetComponent);
    fixture.componentInstance.error = 'boom';
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role=alert]')?.textContent).toContain('boom');
  });
});
