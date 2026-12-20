import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { ResetPasswordComponent } from './reset-password.component';
import { TranslationService } from '../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

describe('ResetPasswordComponent', () => {
  let component: ResetPasswordComponent;
  let httpCtrl: HttpTestingController;

  const routeMock = {
    snapshot: {
      queryParamMap: {
        get: vi.fn().mockReturnValue(null),
      },
    },
  };

  beforeEach(() => {
    vi.clearAllMocks();
    routeMock.snapshot.queryParamMap.get.mockReturnValue(null);
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
        { provide: ActivatedRoute, useValue: routeMock },
      ],
    });

    const fixture = TestBed.createComponent(ResetPasswordComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('onSubmit', () => {
    const fillValid = () => {
      component.token = 'valid-token';
      component.form.patchValue({
        password: 'Abcd1234!',
        password_confirm: 'Abcd1234!',
      });
    };

    it('should POST and set done on success', () => {
      fillValid();
      component.onSubmit();
      expect(component.loading).toBe(true);
      expect(component.errorKey).toBeNull();
      const req = httpCtrl.expectOne('/api/v1/auth/reset-password');
      expect(req.request.method).toBe('POST');
      expect(req.request.body.token).toBe('valid-token');
      req.flush({});
      expect(component.done).toBe(true);
      expect(component.loading).toBe(false);
    });

    it('should set invalid_token error on 400', () => {
      fillValid();
      component.onSubmit();
      httpCtrl.expectOne('/api/v1/auth/reset-password').flush(
        { detail: 'invalid' },
        { status: 400, statusText: 'Bad Request' },
      );
      expect(component.errorKey).toBe('reset_password.error.invalid_token');
      expect(component.loading).toBe(false);
    });
  });
});
