import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { provideRouter, Router } from '@angular/router';
import { LoginComponent } from './login.component';
import { AuthService } from '../../../core/services/auth.service';
import { TranslationService } from '../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  isAuthenticated: vi.fn().mockReturnValue(false),
  isAdmin: vi.fn().mockReturnValue(false),
  login: vi.fn(),
  verify2fa: vi.fn(),
  storeTokens: vi.fn(),
};

describe('LoginComponent', () => {
  let component: LoginComponent;
  let router: Router;

  beforeEach(() => {
    vi.clearAllMocks();
    authMock.isAuthenticated.mockReturnValue(false);
    authMock.isAdmin.mockReturnValue(false);
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: authMock },
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    const fixture = TestBed.createComponent(LoginComponent);
    component = fixture.componentInstance;
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    component.ngOnDestroy();
  });

  describe('onSubmit', () => {

    it('should navigate to dashboard on successful login', () => {
      const navSpy = vi.spyOn(router, 'navigate');
      authMock.login.mockReturnValue(of({ access_token: 'tok', refresh_token: 'ref', requires_2fa: false }));
      component.loginForm.setValue({ email: 'user@test.com', password: 'pass123' });
      component.onSubmit();
      expect(authMock.login).toHaveBeenCalledWith('user@test.com', 'pass123');
      expect(authMock.storeTokens).toHaveBeenCalled();
      expect(navSpy).toHaveBeenCalledWith(['/app/dashboard']);
    });

    it('should set totpRequired when response requires_2fa', () => {
      authMock.login.mockReturnValue(of({ requires_2fa: true, totp_token: 'totp-tok' }));
      component.loginForm.setValue({ email: 'user@test.com', password: 'pass' });
      component.onSubmit();
      expect(component.totpRequired).toBe(true);
    });
  });

  describe('parseLoginErrorKey via onSubmit', () => {
    beforeEach(() => {
      component.loginForm.setValue({ email: 'x@x.com', password: 'pass' });
    });

    it('should block resubmission while cooldown is active', () => {
      authMock.login.mockReturnValue(throwError(() => new HttpErrorResponse({ status: 429 })));
      component.onSubmit();
      vi.clearAllMocks();
      component.loginForm.setValue({ email: 'x@x.com', password: 'pass' });
      component.onSubmit();
      expect(authMock.login).not.toHaveBeenCalled();
    });
  });

  describe('onSubmitTotp errors', () => {
    it('should set error on verify2fa failure', () => {
      authMock.verify2fa.mockReturnValue(throwError(() => new HttpErrorResponse({ status: 401, error: {} })));
      (component as any).pendingTotpToken = 'pending-totp';
      component.totpForm.setValue({ code: '999999' });
      component.onSubmitTotp();
      expect(authMock.verify2fa).toHaveBeenCalled();
      expect(component.errorKey).toMatch(/login\.error\./);
    });
  });
});
