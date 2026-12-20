import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of, throwError } from 'rxjs';
import { ProfileComponent } from './profile.component';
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
  getUserRole: vi.fn().mockReturnValue('MANAGER'),
  getUser: vi.fn().mockReturnValue({ id: 'u1', organization_id: 'org-1' }),
  logout: vi.fn(),
  setup2fa: vi.fn(),
  enable2fa: vi.fn(),
  disable2fa: vi.fn(),
};

const mockUser = {
  id: 'u1',
  display_name: 'Test User',
  email: 'test@example.com',
  role: 'MANAGER',
  totp_enabled: false,
};
const mockNotifPrefs = {
  release_validated: true,
  release_invalidated: true,
  release_pending_reminder: false,
  weekly_digest: true,
};

describe('ProfileComponent', () => {
  let component: ProfileComponent;
  let fixture: ComponentFixture<ProfileComponent>;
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

    fixture = TestBed.createComponent(ProfileComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('saveName', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/me').flush(mockUser);
    });

    it('should PATCH and set nameSaved on success', () => {
      component.nameForm.setValue({ display_name: 'New Name' });
      component.saveName();
      const req = httpCtrl.expectOne('/api/v1/users/me');
      expect(req.request.method).toBe('PATCH');
      req.flush({ ...mockUser, display_name: 'New Name' });
      expect(component.nameSaved()).toBe(true);
    });
  });

  describe('savePassword', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/me').flush(mockUser);
    });

    it('should set pwSaveError on failure', () => {
      component.pwForm.setValue({
        current_password: 'wrong',
        new_password: 'NewPass1!',
        confirm_password: 'NewPass1!',
      });
      component.savePassword();
      httpCtrl
        .expectOne('/api/v1/users/me/password')
        .flush({ detail: 'Wrong password' }, { status: 400, statusText: 'Bad Request' });
      expect(component.pwSaveError()).toBe('Wrong password');
    });
  });

  describe('autoSlug', () => {
    it('should generate slug from org name', () => {
      component.orgForm.patchValue({ name: 'My Company Ltd', slug: '' });
      component.autoSlug();
      expect(component.orgForm.value.slug).toBe('my-company-ltd');
    });
  });

  describe('createOrg error path', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/me').flush(mockUser);
    });

    it('should set orgError on conflict', () => {
      component.orgForm.setValue({ name: 'Existing Org', slug: 'existing-org' });
      component.createOrg();
      httpCtrl
        .expectOne('/api/v1/organizations')
        .flush({ detail: 'Slug already taken' }, { status: 409, statusText: 'Conflict' });
      expect(component.orgError()).toBe('Slug already taken');
      expect(component.orgCreating()).toBe(false);
    });
  });

  describe('saveName fallback error message', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/me').flush(mockUser);
    });

    it('should use fallback message when error has no detail', () => {
      component.nameForm.setValue({ display_name: 'X' });
      component.saveName();
      httpCtrl.expectOne('/api/v1/users/me').flush({}, { status: 500, statusText: 'Error' });
      expect(component.nameSaveError()).toBe('common.error_saving');
    });
  });

  describe('template rendering', () => {
    const renderTemplate = () => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/users/me').flush(mockUser);
      // the cards that are only rendered for non-admins load their own data
      httpCtrl.match('/api/v1/users/u1/api-keys').forEach((r) => r.flush([]));
      httpCtrl.match('/api/v1/notifications/preferences').forEach((r) => r.flush(mockNotifPrefs));
    };

    it('should render loading skeleton', () => {
      component.loading.set(true);
      renderTemplate();
    });

    it('should render org creation form (hasOrg=false, isAdmin=false)', () => {
      component.loading.set(false);
      component.profile.set(mockUser);
      component.hasOrg.set(false);
      component.isAdmin.set(false);
      component.orgCreated.set(false);
      renderTemplate();
    });

    it('should render org created success state', () => {
      component.loading.set(false);
      component.profile.set(mockUser);
      component.hasOrg.set(false);
      component.isAdmin.set(false);
      component.orgCreated.set(true);
      renderTemplate();
    });

    it('should render name save and pw save confirmation states', () => {
      component.loading.set(false);
      component.profile.set(mockUser);
      component.hasOrg.set(true);
      component.isAdmin.set(true);
      component.nameSaved.set(true);
      component.pwSaved.set(true);
      component.nameSaveError.set('some error');
      component.pwSaveError.set('pw error');
      component.orgError.set('org error');
      renderTemplate();
    });
  });
});
