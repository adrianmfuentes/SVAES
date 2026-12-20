import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { TwoFactorCardComponent } from './two-factor-card.component';
import { AuthService } from '../../../../core/services/auth.service';
import { TranslationService } from '../../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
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

describe('TwoFactorCardComponent', () => {
  let component: TwoFactorCardComponent;
  let fixture: ComponentFixture<TwoFactorCardComponent>;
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
    fixture = TestBed.createComponent(TwoFactorCardComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl.verify();
    TestBed.resetTestingModule();
  });

  describe('setupTotp', () => {
    it('should call setup2fa and set totpSetupData on success', () => {
      const setupData = { secret: 'TOTP_SECRET', qr_data_url: 'data:image/png;base64,abc' };
      authMock.setup2fa.mockReturnValue(of(setupData));
      component.setupTotp();
      expect(authMock.setup2fa).toHaveBeenCalled();
      expect(component.totpSetupData()).toEqual(setupData);
      expect(component.totpLoading()).toBe(false);
    });

    it('should set totpError on failure', () => {
      authMock.setup2fa.mockReturnValue(
        throwError(() => ({ error: { detail: '2FA setup failed' }, status: 500 })),
      );
      component.setupTotp();
      expect(component.totpError()).toBe('2FA setup failed');
      expect(component.totpLoading()).toBe(false);
    });
  });

  describe('enableTotp', () => {
    it('should mark form touched if invalid', () => {
      const spy = vi.spyOn(component.totpEnableForm, 'markAllAsTouched');
      component.enableTotp();
      expect(spy).toHaveBeenCalled();
      expect(authMock.enable2fa).not.toHaveBeenCalled();
    });

    it('should call enable2fa and update profile on success', () => {
      authMock.enable2fa.mockReturnValue(of({ success: true }));
      component.profile.set({
        id: 'u1',
        email: 'test@example.com',
        display_name: 'Test',
        role: 'MANAGER',
        totp_enabled: false,
      });
      component.totpEnableForm.setValue({ code: '123456' });
      component.enableTotp();
      expect(authMock.enable2fa).toHaveBeenCalledWith('123456');
      expect(component.profile()?.totp_enabled).toBe(true);
      expect(component.totpLoading()).toBe(false);
    });

    it('should set totpError on failure', () => {
      authMock.enable2fa.mockReturnValue(
        throwError(() => ({ error: { detail: 'Invalid code' }, status: 422 })),
      );
      component.totpEnableForm.setValue({ code: '999999' });
      component.enableTotp();
      expect(component.totpError()).toBe('Invalid code');
    });
  });

  describe('disableTotp', () => {
    it('should mark form touched if invalid', () => {
      const spy = vi.spyOn(component.totpDisableForm, 'markAllAsTouched');
      component.disableTotp();
      expect(spy).toHaveBeenCalled();
      expect(authMock.disable2fa).not.toHaveBeenCalled();
    });

    it('should call disable2fa and update profile on success', () => {
      authMock.disable2fa.mockReturnValue(of({ success: true }));
      component.profile.set({
        id: 'u1',
        email: 'test@example.com',
        display_name: 'Test',
        role: 'MANAGER',
        totp_enabled: true,
      });
      component.totpDisableForm.setValue({ code: '654321' });
      component.disableTotp();
      expect(authMock.disable2fa).toHaveBeenCalledWith('654321');
      expect(component.profile()?.totp_enabled).toBe(false);
      expect(component.totpLoading()).toBe(false);
    });

    it('should set totpError on failure', () => {
      authMock.disable2fa.mockReturnValue(
        throwError(() => ({ error: { detail: 'Code mismatch' }, status: 422 })),
      );
      component.totpDisableForm.setValue({ code: '111111' });
      component.disableTotp();
      expect(component.totpError()).toBe('Code mismatch');
    });
  });

  describe('template rendering', () => {
    it('should render the TOTP setup panel', () => {
      component.profile.set({ ...mockUser, totp_enabled: false });
      component.totpSetupData.set({
        secret: 'ABCD1234',
        qr_data_url: 'data:image/png;base64,abc',
        totp_uri: 'otpauth://totp/x?secret=ABCD1234',
      });
      component.totpError.set('totp error');
      component.totpSuccess.set(true);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.totp-secret').textContent).toContain('ABCD1234');
    });

    it('should render the disable form when TOTP is enabled', () => {
      component.profile.set({ ...mockUser, totp_enabled: true });
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('#totp-disable-code')).not.toBeNull();
    });
  });
});
