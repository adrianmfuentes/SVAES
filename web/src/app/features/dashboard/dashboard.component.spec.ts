import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { provideRouter } from '@angular/router';
import { DashboardComponent } from './dashboard.component';
import { DashboardService, DashboardMetrics, RecentRelease } from './services/dashboard.service';
import { TranslationService } from '../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const mockMetrics: DashboardMetrics = {
  total_releases: 10,
  valid_releases: 8,
  invalid_releases: 1,
  pending_releases: 1,
  total_verifications: 20,
  pass_rate: 80,
  temporal_data: [],
  top_failed_rules: [],
};

const mockReleases: RecentRelease[] = [
  { id: 'r1', created_at: '2025-01-01T00:00:00Z', verdict: 'VALID' },
];

describe('DashboardComponent', () => {
  let component: DashboardComponent;
  let svcMock: { getMetrics: ReturnType<typeof vi.fn>; getRecentReleases: ReturnType<typeof vi.fn> };

  beforeEach(() => {
    svcMock = {
      getMetrics: vi.fn().mockReturnValue(of(mockMetrics)),
      getRecentReleases: vi.fn().mockReturnValue(of(mockReleases)),
    };

    TestBed.configureTestingModule({
      schemas: [NO_ERRORS_SCHEMA],
      providers: [
        provideRouter([]),
        { provide: DashboardService, useValue: svcMock },
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    const fixture = TestBed.createComponent(DashboardComponent);
    component = fixture.componentInstance;
  });

  describe('headline', () => {
    const withMetrics = (patch: Partial<DashboardMetrics>) => {
      component.metrics.set({ ...mockMetrics, ...patch });
      return component.headline();
    };

    it('is null until metrics arrive', () => {
      expect(component.headline()).toBeNull();
    });

    it('puts invalid releases first, singular and plural', () => {
      expect(withMetrics({ invalid_releases: 1 })).toEqual({
        key: 'dashboard.headline_invalid_one',
        params: { n: 1 },
        tone: 'invalid',
      });
      expect(withMetrics({ invalid_releases: 3 })?.key).toBe('dashboard.headline_invalid_other');
    });

    it('falls back to pending releases when none are invalid', () => {
      expect(withMetrics({ invalid_releases: 0, pending_releases: 1 })?.key).toBe('dashboard.headline_pending_one');
      expect(withMetrics({ invalid_releases: 0, pending_releases: 4 })?.key).toBe('dashboard.headline_pending_other');
    });

    it('reports all clear, or an empty organisation', () => {
      expect(withMetrics({ invalid_releases: 0, pending_releases: 0 })?.tone).toBe('ok');
      expect(withMetrics({ invalid_releases: 0, pending_releases: 0, total_releases: 0 })?.key).toBe('dashboard.headline_empty');
    });
  });

  describe('ngOnInit', () => {
    it('should load metrics and set data', () => {
      component.ngOnInit();
      expect(svcMock.getMetrics).toHaveBeenCalled();
      expect(component.metrics()).toEqual(mockMetrics);
      expect(component.metricsLoading()).toBe(false);
      expect(component.updatedAt()).toBeTruthy();
    });

    it('should load recent releases', () => {
      component.ngOnInit();
      expect(svcMock.getRecentReleases).toHaveBeenCalled();
      expect(component.recentReleases()).toEqual(mockReleases);
      expect(component.releasesLoading()).toBe(false);
    });

    it('should set metrics error on failure', () => {
      svcMock.getMetrics.mockReturnValue(throwError(() => new Error('fail')));
      component.ngOnInit();
      expect(component.metricsError()).toBe('system.error.loading_metrics');
    });

    it('should set releases error on failure', () => {
      svcMock.getRecentReleases.mockReturnValue(throwError(() => new Error('fail')));
      component.ngOnInit();
      expect(component.releasesError()).toBe('releases.loading_error');
    });
  });

  describe('refresh', () => {
    it('reloads the metrics without blanking the page and stamps the time', () => {
      component.ngOnInit();
      const before = component.updatedAt();
      component.refresh();
      expect(component.metricsLoading()).toBe(false);
      expect(component.refreshing()).toBe(false);
      expect(component.updatedAt()).toBe(before);
      expect(component.metrics()).toEqual(mockMetrics);
    });

    it('reports the age as just now right after a load', () => {
      component.ngOnInit();
      expect(component.age()).toEqual({ key: 'dashboard.updated_now', params: {} });
    });
  });
});
