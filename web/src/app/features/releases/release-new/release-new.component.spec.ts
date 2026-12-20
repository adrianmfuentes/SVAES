import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, Router, ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { ReleaseNewComponent } from './release-new.component';
import { TranslationService } from '../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const mockProjects = [
  { id: 'proj-1', name: 'Alpha' },
  { id: 'proj-2', name: 'Beta' },
];

const createMockActivatedRoute = (releaseId: string | null = null) => ({
  snapshot: {
    paramMap: {
      get: vi.fn().mockReturnValue(releaseId),
    },
  },
});

describe('ReleaseNewComponent', () => {
  let component: ReleaseNewComponent;
  let fixture: ComponentFixture<ReleaseNewComponent>;
  let httpCtrl: HttpTestingController;
  let router: Router;
  let route: ActivatedRoute;

  beforeEach(() => {
    vi.clearAllMocks();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
        { provide: ActivatedRoute, useValue: createMockActivatedRoute() },
      ],
    });

    fixture = TestBed.createComponent(ReleaseNewComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
    route = TestBed.inject(ActivatedRoute);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('submit', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/projects').flush(mockProjects);
    });

    it('should set submitError on POST failure', () => {
      component.form.setValue({ project_id: 'proj-1', name: 'Bad', version: '1.0.0', description: '' });
      component.submit();
      httpCtrl.expectOne('/api/v1/projects/proj-1/releases').flush(
        { detail: 'Server error' },
        { status: 500, statusText: 'Error' }
      );
      expect(component.submitError()).toBe('Server error');
      expect(component.submitting()).toBe(false);
    });
  });

  describe('edit mode submit', () => {

    it('should set edit_error on PATCH failure', () => {
      const releaseId = 'rel-123';
      TestBed.resetTestingModule();
      TestBed.configureTestingModule({
        providers: [
          provideRouter([]),
          provideHttpClient(),
          provideHttpClientTesting(),
          { provide: TranslationService, useValue: tsMock },
          { provide: ActivatedRoute, useValue: createMockActivatedRoute(releaseId) },
        ],
      });

      const editFixture = TestBed.createComponent(ReleaseNewComponent);
      const editComponent = editFixture.componentInstance;
      const editHttpCtrl = TestBed.inject(HttpTestingController);

      editFixture.detectChanges();
      editHttpCtrl.expectOne(`/api/v1/releases/${releaseId}`).flush({
        name: 'Old Name',
        version: '1.0.0',
        description: '',
      });

      editComponent.releaseId = releaseId;
      editComponent.form.setValue({ project_id: '', name: 'Updated', version: '2.0.0', description: '' });
      editComponent.submit();

      editHttpCtrl.expectOne(`/api/v1/releases/${releaseId}`).flush(
        { detail: 'Edit failed' },
        { status: 500, statusText: 'Error' }
      );

      expect(editComponent.submitError()).toBe('Edit failed');
      expect(editComponent.submitting()).toBe(false);
      editHttpCtrl.verify();
    });
  });

  describe('form validation', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/projects').flush(mockProjects);
    });

    it('should show required error when name is empty', () => {
      component.form.setValue({ project_id: 'proj-1', name: '', version: '1.0.0', description: '' });
      component.form.get('name')?.markAsTouched();
      fixture.detectChanges();

      const errorEl = fixture.nativeElement.querySelector('.field-error');
      expect(errorEl).toBeTruthy();
    });
  });
});
