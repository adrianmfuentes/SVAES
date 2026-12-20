import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { ReleaseDetailComponent } from './release-detail.component';
import { TranslationService } from '../../../core/i18n/translation.service';
import { ToastService } from '../../../core/services/toast.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => {
    const translations: Record<string, string> = {
      'verdict.VALID': 'VALID',
      'verdict.VALID_WITH_WARNINGS': 'WITH_WARNINGS',
      'verdict.INVALID': 'INVALID',
      'verdict.NOT_EVALUATED': 'NOT_EVALUATED',
      'verdict.WITH_WARNINGS': 'WITH_WARNINGS',
      'verdict.WARNING': 'WARNING',
      'verdict.FAILED': 'FAILED',
      'verdict.PASSED': 'PASSED',
      'verdict.ERROR': 'ERROR',
      'verdict.SKIPPED': 'SKIPPED',
      'rule_result.VALID': 'PASSED',
      'rule_result.WITH_WARNINGS': 'WITH_WARNINGS',
      'rule_result.INVALID': 'FAILED',
      'rule_result.NOT_EVALUATED': 'NOT_EVALUATED',
      'rule_result.WARNING': 'WARNING',
      'rule_result.FAILED': 'FAILED',
      'rule_result.PASSED': 'PASSED',
      'rule_result.ERROR': 'ERROR',
      'rule_result.SKIPPED': 'SKIPPED',
      'admin.error_loading_access_requests': 'Error loading access requests',
    };
    return translations[key] ?? key;
  }),
  currentLang: 'es',
  lang$: of('es'),
};

const routeMock = {
  paramMap: of({ get: (key: string) => (key === 'id' ? 'release-abc' : null) }),
};

const mockRelease = {
  id: 'release-abc',
  name: 'v1.0.0',
  version: '1.0.0',
  description: '',
  status: 'valida',
  project_id: 'proj-1',
  profile_id: 'prof-1',
  created_by: 'u1',
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
};
const mockResult = {
  id: 'res-1',
  release_id: 'release-abc',
  verdict: 'VALID',
  rule_results: [],
  summary: { VALID: 5, INVALID: 1 },
  duration_ms: 100,
  executed_at: '2025-01-01T00:00:00Z',
};

describe('ReleaseDetailComponent', () => {
  let component: ReleaseDetailComponent;
  let fixture: ComponentFixture<ReleaseDetailComponent>;
  let httpCtrl: HttpTestingController;

  beforeEach(() => {
    TestBed.resetTestingModule();
    vi.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
        { provide: ActivatedRoute, useValue: routeMock },
      ],
    });

    fixture = TestBed.createComponent(ReleaseDetailComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
    (component as any).releaseId = '';
    (component as any).verifying.set?.(false);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('verdictIcon', () => {

    it('should return X for INVALID', () => {
      component.latestResult.set({ ...mockResult, verdict: 'INVALID' });
      expect(component.verdictIcon()).toBe('✕');
    });
  });

  describe('launchVerification', () => {
    it('should POST verify and reload on success', () => {
      const mockNotification = {
        permission: 'default',
        requestPermission: vi.fn().mockResolvedValue('granted'),
      };
      vi.stubGlobal('Notification', mockNotification);
      const mockArtifact = {
        id: 'art-1',
        release_id: 'release-abc',
        connector_instance_id: 'ci1',
        connector_implementation: 'JIRA',
        artifact_type: 'TAREA',
        external_ref: 'REF-1',
      };

      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/releases/release-abc').flush(mockRelease);
      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts').flush([mockArtifact]);
      httpCtrl.expectOne('/api/v1/releases/release-abc/results').flush([mockResult]);

      component.launchVerification();
      expect(component.verifying()).toBe(true);

      httpCtrl
        .expectOne('/api/v1/releases/release-abc/verify')
        .flush({ task_id: 't1', status: 'pending' });
      httpCtrl.expectOne('/api/v1/tasks/t1').flush({});
      httpCtrl
        .expectOne('/api/v1/releases/release-abc')
        .flush({ ...mockRelease, status: 'valida' });

      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts').flush([]);
      httpCtrl.expectOne('/api/v1/releases/release-abc/results').flush([mockResult]);
      httpCtrl.expectOne('/api/v1/releases/release-abc').flush(mockRelease);

      expect(component.verifying()).toBe(false);
    });

    it('should set error and stop verifying on failure', () => {
      const mockArtifact = {
        id: 'art-1',
        release_id: 'release-abc',
        connector_instance_id: 'ci1',
        connector_implementation: 'JIRA',
        artifact_type: 'TAREA',
        external_ref: 'REF-1',
      };

      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/releases/release-abc').flush(mockRelease);
      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts').flush([mockArtifact]);
      httpCtrl.expectOne('/api/v1/releases/release-abc/results').flush([]);

      component.launchVerification();
      httpCtrl
        .expectOne('/api/v1/releases/release-abc/verify')
        .flush({ detail: 'Verification failed' }, { status: 409, statusText: 'Conflict' });
      expect(component.verifying()).toBe(false);
    });
  });

  describe('loadResultDetail', () => {
    it('should fetch and set a specific result', () => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/releases/release-abc').flush(mockRelease);
      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts').flush([]);
      httpCtrl.expectOne('/api/v1/releases/release-abc/results').flush([mockResult]);

      const detailResult = { ...mockResult, id: 'res-2', verdict: 'INVALID' };
      component.loadResultDetail('res-2');
      httpCtrl.expectOne('/api/v1/releases/release-abc/results/res-2').flush(detailResult);
      expect(component.latestResult()?.id).toBe('res-2');
    });
  });

  describe('template rendering', () => {
    const mockRuleResult = {
      rule_id: 'r1',
      rule_name: 'Rule',
      verdict: 'VALID',
      evidence: '' as string,
      message: '',
      result: 'PASSED',
    };
    const fullResult = {
      ...mockResult,
      verdict: 'VALID',
      rule_results: [mockRuleResult],
      summary: { VALID: 1 },
    };
    const renderTemplate = () => {
      fixture.detectChanges();
      const requests = httpCtrl.match(() => true);
      if (requests.length > 0) {
        requests[0]?.flush(mockRelease);
        requests[1]?.flush([]);
        requests[2]?.flush([]);
      }
    };

    it('should render loaded release with VALID result', () => {
      component.loading.set(false);
      component.release.set(mockRelease);
      component.latestResult.set(fullResult);
      component.artifacts.set([]);
      component.verificationHistory.set([fullResult]);
      component.verifying.set(false);
      renderTemplate();
    });
  });
});

describe('ReleaseDetailComponent — with ToastService', () => {
  let component: ReleaseDetailComponent;
  let fixture: ComponentFixture<ReleaseDetailComponent>;
  let httpCtrl: HttpTestingController;

  const toastMock = { error: vi.fn(), info: vi.fn(), success: vi.fn() };

  beforeEach(() => {
    TestBed.resetTestingModule();
    vi.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
        { provide: ActivatedRoute, useValue: routeMock },
        { provide: ToastService, useValue: toastMock },
      ],
    });

    fixture = TestBed.createComponent(ReleaseDetailComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('cancelVerification', () => {
    afterEach(() => {
      vi.useRealTimers();
      vi.restoreAllMocks();
    });

    it('should POST cancel, call stopPolling, and set verifying to false on success', () => {
      vi.useFakeTimers();

      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/releases/release-abc').flush(mockRelease);
      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts').flush([]);
      httpCtrl.expectOne('/api/v1/releases/release-abc/results').flush([]);

      component.verifying.set(true);
      component.showVerifyNotice.set(true);

      const stopPollingSpy = vi.spyOn(component as any, 'stopPolling');
      vi.spyOn(component as any, 'reloadData').mockImplementation(() => {});

      component.cancelVerification();
      httpCtrl.expectOne('/api/v1/releases/release-abc/cancel').flush({ cancelled: true });

      expect(stopPollingSpy).toHaveBeenCalled();
      expect(component.verifying()).toBe(false);
      expect(component.showVerifyNotice()).toBe(false);
      expect(toastMock.info).toHaveBeenCalled();

      vi.useRealTimers();
    });
  });

  describe('confirmDeleteArtifact', () => {
    it('should DELETE artifact and update artifacts list on success', () => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/releases/release-abc').flush(mockRelease);
      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts').flush([]);
      httpCtrl.expectOne('/api/v1/releases/release-abc/results').flush([]);

      const art1 = {
        id: 'art-1',
        release_id: 'release-abc',
        connector_instance_id: 'ci1',
        connector_implementation: 'JIRA',
        artifact_type: 'TAREA',
        external_ref: 'REF-1',
      };
      const art2 = {
        id: 'art-2',
        release_id: 'release-abc',
        connector_instance_id: 'ci2',
        connector_implementation: 'GIT',
        artifact_type: 'CODIGO',
        external_ref: 'REF-2',
      };
      component.artifacts.set([art1, art2]);
      component.artifactToDelete.set('art-1');

      component.confirmDeleteArtifact();
      httpCtrl.expectOne('/api/v1/releases/release-abc/artifacts/art-1').flush({});

      expect(component.artifacts().length).toBe(1);
      expect(component.artifacts()[0].id).toBe('art-2');
      expect(component.artifactToDelete()).toBeNull();
      expect(toastMock.success).toHaveBeenCalled();
    });
  });
});
