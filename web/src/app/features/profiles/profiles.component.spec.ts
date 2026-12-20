import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { ProfilesComponent } from './profiles.component';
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
  getUser: vi.fn().mockReturnValue({ id: 'u1', organization_id: 'org-abc' }),
};

const mockProfile = { id: 'p1', name: 'Profile A', description: 'Desc', rules_count: 3, is_template: false };

describe('ProfilesComponent', () => {
  let component: ProfilesComponent;
  let fixture: ComponentFixture<ProfilesComponent>;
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

    fixture = TestBed.createComponent(ProfilesComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('submitProfile', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/organizations/org-abc/profiles').flush([]);
    });

    it('should POST new profile and close modal', () => {
      component.openCreate();
      component.profileForm.setValue({ name: 'New', description: 'Desc', schedule: '' });
      component.submitProfile();
      const req = httpCtrl.expectOne('/api/v1/organizations/org-abc/profiles');
      expect(req.request.method).toBe('POST');
      req.flush({ ...mockProfile, id: 'p2', name: 'New' });
      expect(component.showModal()).toBe(false);
      expect(component.orgProfiles()).toHaveLength(1);
    });

    it('should PATCH existing profile', () => {
      component.templates.set([mockProfile]);
      component.openEdit(mockProfile);
      httpCtrl.expectOne('/api/v1/profiles/p1').flush({ ...mockProfile, rules: [] });
      component.profileForm.setValue({ name: 'Updated', description: 'Desc', schedule: '' });
      component.submitProfile();
      const req = httpCtrl.expectOne(`/api/v1/profiles/${mockProfile.id}`);
      expect(req.request.method).toBe('PATCH');
      req.flush({ ...mockProfile, name: 'Updated' });
      expect(component.showModal()).toBe(false);
    });
  });

  describe('deleteProfile', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/organizations/org-abc/profiles').flush([mockProfile]);
    });

    it('should remove profile from orgProfiles on success', () => {
      component.deleteProfile(mockProfile);
      httpCtrl.expectOne(`/api/v1/profiles/${mockProfile.id}`).flush({});
      expect(component.orgProfiles()).toHaveLength(0);
      expect(component.deletingId()).toBeNull();
    });
  });

  describe('template rendering', () => {
    const renderTemplate = () => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-abc/profiles').flush([]);
    };

    it('should render profiles list', () => {
      component.loading.set(false);
      component.orgProfiles.set([mockProfile]);
      component.templates.set([{ ...mockProfile, id: 'tmpl-1', is_template: true }]);
      renderTemplate();
      const table = fixture.nativeElement.querySelector('.data-table');
      expect(table).toBeTruthy();
      expect(table.textContent).toContain('Profile A');
    });

    it('should render empty state', () => {
      component.loading.set(false);
      component.orgProfiles.set([]);
      component.templates.set([]);
      renderTemplate();
      const empty = fixture.nativeElement.querySelector('.empty-state');
      expect(empty).toBeTruthy();
      expect(empty.textContent).toContain('profiles.no_profiles');
    });
  });
});
