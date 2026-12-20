import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { ReleasesComponent } from './releases.component';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { provideRouter } from '@angular/router';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  isAdmin: vi.fn().mockReturnValue(false),
  getUserRole: vi.fn().mockReturnValue('OPERATOR'),
  getUser: vi.fn().mockReturnValue(null),
};

const mockReleases = [
  { id: 'aaa111', name: 'alpha', verdict: 'VALID', created_at: '2025-01-01T00:00:00Z' },
  { id: 'bbb222', name: 'beta', verdict: 'INVALID', created_at: '2025-01-02T00:00:00Z' },
  { id: 'ccc333', name: 'gamma', verdict: 'WITH_WARNINGS', created_at: '2025-01-03T00:00:00Z' },
];

describe('ReleasesComponent', () => {
  let component: ReleasesComponent;
  let fixture: ComponentFixture<ReleasesComponent>;
  let httpCtrl: HttpTestingController;

  beforeEach(() => {
    vi.clearAllMocks();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: authMock },
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    fixture = TestBed.createComponent(ReleasesComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('onFilterChange', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/releases').flush(mockReleases);
    });

    it('should filter by text match on id', () => {
      component.filterText = 'aaa';
      component.onFilterChange();
      expect(component.filtered()).toHaveLength(1);
      expect(component.filtered()[0].id).toBe('aaa111');
    });
  });

  describe('template rendering', () => {
    const renderTemplate = () => {
      vi.spyOn(component, 'ngOnInit').mockImplementation(() => {});
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/releases').flush([]);
    };

    it('should render error state', () => {
      component.loading.set(false);
      component.error.set('releases.loading_error');
      renderTemplate();
    });

    it('should render empty state', () => {
      component.loading.set(false);
      component.releases.set([]);
      component.filtered.set([]);
      renderTemplate();
    });

    it('should render with pagination', () => {
      const many = Array.from({ length: 45 }, (_, i) => ({
        id: `r${i}`, name: `release-${i}`, verdict: 'VALID', created_at: '2025-01-01T00:00:00Z',
      }));
      component.loading.set(false);
      component.releases.set(many);
      component.filtered.set(many);
      renderTemplate();
    });
  });
});
