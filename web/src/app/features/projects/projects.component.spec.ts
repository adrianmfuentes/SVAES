import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { ProjectsComponent } from './projects.component';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

interface MockUser {
  id: string;
  email: string;
  display_name: string;
  role: 'OPERATOR' | 'ADMIN' | 'MANAGER';
  organization_id: string;
}

interface Project {
  id: string;
  name: string;
  description: string;
  profile_id: string | null;
  is_archived: boolean;
  created_at: string | null;
}

const createMockAuthService = (user: MockUser | null) => ({
  getUser: vi.fn(() => user),
  getUserRole: vi.fn(() => user?.role ?? ''),
});

const mockProjects: Project[] = [
  { id: 'proj-1', name: 'Alpha', description: 'First project', profile_id: 'prof-1', is_archived: false, created_at: '2024-01-15T10:00:00Z' },
  { id: 'proj-2', name: 'Beta', description: '', profile_id: 'prof-2', is_archived: false, created_at: '2024-02-20T14:30:00Z' },
  { id: 'proj-3', name: 'Archived', description: 'Old project', profile_id: null, is_archived: true, created_at: '2023-06-01T08:00:00Z' },
];

describe('ProjectsComponent', () => {
  let component: ProjectsComponent;
  let fixture: ComponentFixture<ProjectsComponent>;
  let httpCtrl: HttpTestingController;
  let authService: ReturnType<typeof createMockAuthService>;

  const managerUser: MockUser = {
    id: 'user-1',
    email: 'manager@test.com',
    display_name: 'Manager User',
    role: 'MANAGER',
    organization_id: 'org-1',
  };

  const operatorUser: MockUser = {
    id: 'user-2',
    email: 'operator@test.com',
    display_name: 'Operator User',
    role: 'OPERATOR',
    organization_id: 'org-1',
  };

  beforeEach(() => {
    authService = createMockAuthService(managerUser);

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: authService },
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    fixture = TestBed.createComponent(ProjectsComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('projects table', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/projects').flush(mockProjects);
      fixture.detectChanges();
    });

    it('should show empty state when no projects', () => {
      component.projects.set([]);
      fixture.detectChanges();

      const emptyState = fixture.nativeElement.querySelector('.empty-state');
      expect(emptyState).toBeTruthy();
      expect(fixture.nativeElement.querySelector('.empty-text')).toBeTruthy();
    });
  });

  describe('archive modal', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/projects').flush(mockProjects);
    });

    it('should handle archive error', () => {
      component.confirmArchive(mockProjects[0]);
      component.archive();

      httpCtrl.expectOne('/api/v1/organizations/org-1/projects/proj-1/archive').flush('', { status: 500, statusText: 'Error' });
      fixture.detectChanges();

      expect(component.archiving()).toBe(false);
    });
  });

  describe('unarchive', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/projects').flush(mockProjects);
    });

    it('should unarchive project successfully', () => {
      component.unarchive(mockProjects[2]);

      const req = httpCtrl.expectOne('/api/v1/organizations/org-1/projects/proj-3/unarchive');
      expect(req.request.method).toBe('POST');
      req.flush({});
      fixture.detectChanges();

      expect(component.projects()[2].is_archived).toBe(false);
    });
  });

  describe('edit modal', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/projects').flush(mockProjects);
    });

    it('should save edited project successfully', () => {
      component.openEdit(mockProjects[0]);
      httpCtrl.expectOne('/api/v1/organizations/org-1/profiles').flush([]);
      component.editName.set('Alpha Updated');
      component.editDescription.set('New description');
      component.saveEdit();

      const req = httpCtrl.expectOne('/api/v1/projects/proj-1');
      expect(req.request.method).toBe('PATCH');
      expect(req.request.body).toEqual({ name: 'Alpha Updated', description: 'New description', profile_id: 'prof-1' });
      req.flush({ id: 'proj-1', name: 'Alpha Updated', description: 'New description', profile_id: 'prof-1', is_archived: false, created_at: mockProjects[0].created_at });

      expect(component.editSubmitting()).toBe(false);
      expect(component.projects()[0].name).toBe('Alpha Updated');
      expect(component.editingProject()).toBeNull();
    });

    it('should handle edit error', () => {
      component.openEdit(mockProjects[0]);
      httpCtrl.expectOne('/api/v1/organizations/org-1/profiles').flush([]);
      component.saveEdit();

      httpCtrl.expectOne('/api/v1/projects/proj-1').flush({ detail: 'Perfil inválido' }, { status: 409, statusText: 'Conflict' });

      expect(component.editSubmitting()).toBe(false);
      expect(component.editError()).toBe('Perfil inválido');
    });
  });
});
