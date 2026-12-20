import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { FormBuilder, FormControl } from '@angular/forms';
import { ActivateAccountComponent, passwordMatchValidator, passwordStrengthValidator } from './activate-account.component';
import { TranslationService } from '../../../core/i18n/translation.service';
import { AuthService } from '../../../core/services/auth.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  storeTokens: vi.fn(),
};

const routeMock = {
  snapshot: {
    queryParamMap: { get: vi.fn().mockReturnValue(null) },
  },
};

describe('ActivateAccountComponent', () => {
  let component: ActivateAccountComponent;
  let httpCtrl: HttpTestingController;

  const fillValid = () => {
    component.activateForm.patchValue({
      activation_code: 'TOKEN123',
      password: 'Secure1!',
      password_confirm: 'Secure1!',
    });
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
        { provide: AuthService, useValue: authMock },
        { provide: ActivatedRoute, useValue: routeMock },
      ],
    });

    const fixture = TestBed.createComponent(ActivateAccountComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('onSubmit', () => {

    it('should POST and set activationSuccess on success', () => {
      fillValid();
      component.onSubmit();
      const req = httpCtrl.expectOne('/api/v1/auth/activate');
      expect(req.request.method).toBe('POST');
      req.flush({ access_token: 'access-tok' });
      expect(component.activationSuccess).toBe(true);
    });
  });
});
