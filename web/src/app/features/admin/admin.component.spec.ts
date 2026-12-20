import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { AdminComponent } from './admin.component';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { provideRouter } from '@angular/router';

const tsMock = {
  translateInstant: vi.fn((key: string) => {
    const translations: Record<string, string> = {
      'admin.error_loading_access_requests': 'Error loading access requests',
    };
    return translations[key] ?? key;
  }),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  isAdmin: vi.fn().mockReturnValue(true),
  getUserRole: vi.fn().mockReturnValue('MANAGER'),
  getUser: vi.fn().mockReturnValue({ id: 'user-123', organization_id: 'org-1' }),
};

describe('AdminComponent', () => {
  let component: AdminComponent;
  let fixture: ComponentFixture<AdminComponent>;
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

    fixture = TestBed.createComponent(AdminComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('setArStatus', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/organizations').flush([]);
      component.setTab('access-requests');
      httpCtrl.expectOne('/api/v1/access-requests?status=PENDING').flush([]);
    });

    it('should update arStatus and reload', () => {
      component.setArStatus('APPROVED');
      httpCtrl.expectOne('/api/v1/access-requests?status=APPROVED').flush([]);
      expect(component.arStatus()).toBe('APPROVED');
    });
  });

  describe('relativeDate', () => {

    it('should return days for <30 days', () => {
      const ago = new Date(Date.now() - 5 * 86400000).toISOString();
      component.relativeDate(ago);
      expect(tsMock.translateInstant).toHaveBeenCalledWith('releases.relative_days', { n: 5 });
    });
  });

  describe('loadUsers', () => {
    it('should load users and anonymize them', () => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/organizations').flush([]);
      component.setTab('users');
      const req = httpCtrl.expectOne('/api/v1/admin/users?limit=200');
      req.flush([{ id: 'user-abc', email: 'real@example.com', display_name: 'Real Name', role: 'OPERATOR', is_active: true }]);
      expect(component.users()).toHaveLength(1);
      expect(component.users()[0].email).toContain('anonymous.local');
      expect(component.usersLoading()).toBe(false);
    });
  });

  describe('template rendering', () => {
    const mockOrgs = [{ id: 'org-1', name: 'Org A', slug: 'org-a' }];
    const mockUsers = [{ id: 'u1', email: 'a@b.com', display_name: 'User', role: 'OPERATOR', is_active: true }];
    const mockAR = [{ id: 'ar-1', requester_name: 'Jane', requester_email: 'j@example.com', organization_name: 'Org', status: 'PENDING' as const, created_at: new Date().toISOString() }];

    const renderTemplate = (flushOrgLoad = true) => {
      fixture.detectChanges();
      if (flushOrgLoad) {
        httpCtrl.expectOne('/api/v1/organizations').flush(mockOrgs);
      }
    };

    it('should render users tab', () => {
      component.activeTab.set('users');
      component.usersLoading.set(false);
      component.users.set(mockUsers);
      renderTemplate();
    });

    it('should render users tab error', () => {
      component.activeTab.set('users');
      component.usersLoading.set(false);
      component.usersError.set('Error');
      renderTemplate();
    });

    it('should render access-requests tab with data', () => {
      component.activeTab.set('access-requests');
      component.arLoading.set(false);
      component.accessRequests.set(mockAR);
      renderTemplate();
    });

    it('should render access-requests tab error and success', () => {
      component.activeTab.set('access-requests');
      component.arLoading.set(false);
      component.arError.set('Load failed');
      component.arSuccess.set('Done');
      renderTemplate();
    });

    it('should render empty states', () => {
      component.orgsLoading.set(false);
      component.orgs.set([]);
      renderTemplate();
      component.activeTab.set('users');
      component.usersLoading.set(false);
      component.users.set([]);
      renderTemplate(false);
      component.activeTab.set('access-requests');
      component.arLoading.set(false);
      component.accessRequests.set([]);
      renderTemplate(false);
    });
  });
});
