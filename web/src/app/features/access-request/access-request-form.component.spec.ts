import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { AccessRequestFormComponent } from './access-request-form.component';
import { TranslationService } from '../../core/i18n/translation.service';
import { provideRouter } from '@angular/router';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

describe('AccessRequestFormComponent', () => {
  let component: AccessRequestFormComponent;
  let httpCtrl: HttpTestingController;

  beforeEach(() => {
    vi.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    const fixture = TestBed.createComponent(AccessRequestFormComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpCtrl.verify());

  describe('updateSlug', () => {
    it('should set slugPreview based on organization_name', () => {
      component.requestForm.patchValue({ organization_name: 'Acme Corp' });
      component.updateSlug();
      expect(component.slugPreview()).toBe('acme-corp');
    });
  });

  describe('handleFormSubmit', () => {
    it('should advance to step 2 when step 1 is valid', () => {
      component.requestForm.patchValue({ requester_name: 'Jane Smith', requester_email: 'jane@example.com' });
      component.currentStep.set(1);
      component.handleFormSubmit();
      expect(component.currentStep()).toBe(2);
    });

    it('should advance to step 3 when step 2 is valid', () => {
      component.requestForm.patchValue({ organization_name: 'Valid Org', organization_description: '' });
      component.currentStep.set(2);
      component.handleFormSubmit();
      expect(component.currentStep()).toBe(3);
    });
  });

  describe('onSubmit', () => {
    const fillValid = (comp: AccessRequestFormComponent) => {
      comp.requestForm.patchValue({
        requester_name: 'Jane Smith',
        requester_email: 'jane@example.com',
        organization_name: 'Acme Corp',
        organization_description: 'A great company',
      });
    };

    it('should set no_connection error on status 0', () => {
      fillValid(component);
      component.onSubmit();
      httpCtrl.expectOne('/api/v1/access-requests').flush({}, { status: 0, statusText: '' });
      expect(component.errorMessage()).toBe('login.error.no_connection');
    });
  });
});
