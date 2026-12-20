import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Router, ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { ProjectNewComponent } from './project-new.component';
import { AuthService } from '../../../core/services/auth.service';
import { TranslationService } from '../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const createMockActivatedRoute = (releaseId: string | null = null) => ({
  snapshot: {
    paramMap: {
      get: vi.fn().mockReturnValue(releaseId),
    },
  },
});

interface MockUser {
  id: string;
  email: string;
  display_name: string;
  role: 'OPERATOR' | 'ADMIN' | 'MANAGER';
  organization_id: string;
}

interface Profile {
  id: string;
  name: string;
  is_system?: boolean;
  is_default?: boolean;
}

const createMockAuthService = (user: MockUser | null) => ({
  getUser: vi.fn(() => user),
  getUserRole: vi.fn(() => user?.role ?? ''),
});

const mockProfiles: Profile[] = [
  { id: 'prof-1', name: 'System Profile', is_system: true },
  { id: 'prof-2', name: 'Custom Default', is_default: true },
  { id: 'prof-3', name: 'Custom No Default' },
];

describe('ProjectNewComponent', () => {
  let component: ProjectNewComponent;
  let fixture: ComponentFixture<ProjectNewComponent>;
  let httpCtrl: HttpTestingController;
  let router: Router;
  let authService: ReturnType<typeof createMockAuthService>;
  const routerMock = { navigate: vi.fn().mockResolvedValue(true) } as unknown as Router;

  const userWithOrg: MockUser = {
    id: 'user-1',
    email: 'test@test.com',
    display_name: 'Test User',
    role: 'MANAGER',
    organization_id: 'org-1',
  };

  beforeEach(() => {
    authService = createMockAuthService(userWithOrg);

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: authService },
        { provide: TranslationService, useValue: tsMock },
        { provide: Router, useValue: routerMock },
        { provide: ActivatedRoute, useValue: createMockActivatedRoute() },
      ],
    });

    fixture = TestBed.createComponent(ProjectNewComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('submit', () => {
    beforeEach(() => {
      vi.spyOn(component, 'ngOnInit').mockImplementation(() => {});
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/profiles').flush(mockProfiles);
    });

    it('should set submitError on POST failure with detail', () => {
      component.form.setValue({ name: 'Bad', description: '', profile_id: 'prof-1' });
      component.submit();

      httpCtrl.expectOne('/api/v1/organizations/org-1/projects').flush(
        { detail: 'Project already exists' },
        { status: 400, statusText: 'Bad Request' }
      );
      fixture.detectChanges();

      expect(component.submitError()).toBe('Project already exists');
      expect(component.submitting()).toBe(false);
    });
  });

  describe('form validation', () => {
    beforeEach(() => {
      vi.spyOn(component, 'ngOnInit').mockImplementation(() => {});
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/profiles').flush(mockProfiles);
    });

    it('should show required error when name is empty and touched', () => {
      component.form.get('name')?.setValue('');
      component.form.get('name')?.markAsTouched();
      fixture.detectChanges();

      const errorEl = fixture.nativeElement.querySelector('.field-error');
      expect(errorEl).toBeTruthy();
      expect(errorEl.textContent).toContain('project_new.name_required');
    });

    it('should show maxlength error when name exceeds limit', () => {
      const longName = 'a'.repeat(101);
      component.form.get('name')?.setValue(longName);
      component.form.get('name')?.markAsTouched();
      fixture.detectChanges();

      const errorEl = fixture.nativeElement.querySelector('.field-error');
      expect(errorEl).toBeTruthy();
      expect(errorEl.textContent).toContain('common.max_chars');
    });

    it('should show maxlength error for description', () => {
      const longDesc = 'a'.repeat(501);
      component.form.get('description')?.setValue(longDesc);
      component.form.get('description')?.markAsTouched();
      fixture.detectChanges();

      const errorEl = fixture.nativeElement.querySelector('.field-error');
      expect(errorEl).toBeTruthy();
    });
  });
});
