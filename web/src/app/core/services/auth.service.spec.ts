import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import {
  AuthService,
  getAccessToken,
  clearAccessToken,
  setAccessToken,
  LoginStep1Response,
  TotpSetupResponse,
  Organization,
  UserInfo,
} from './auth.service';

function createJwt(payload: object): string {
  const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const body = btoa(JSON.stringify(payload));
  return `${header}.${body}.signature`;
}

describe('AuthService', () => {
  let service: AuthService;
  let controller: HttpTestingController;
  let router: Router;

  beforeEach(() => {
    TestBed.resetTestingModule();
    clearAccessToken();
    localStorage.clear();

    const routerMock = {
      navigate: vi.fn().mockResolvedValue(true),
    };

    TestBed.configureTestingModule({
      providers: [
        AuthService,
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: routerMock },
      ],
    });

    service = TestBed.inject(AuthService);
    controller = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    controller?.verify();
    localStorage.clear();
    TestBed.resetTestingModule();
  });

  describe('login', () => {
    it('should POST /api/v1/auth/login and store tokens when login succeeds without 2FA', async () => {
      const response: LoginStep1Response = {
        requires_2fa: false,
        access_token: createJwt({ sub: 'u1', role: 'OPERATOR' }),
        refresh_token: 'refresh-abc',
        user_id: 'u1',
        role: 'OPERATOR',
      };

      const promise = firstValueFrom(service.login('test@test.com', 'password'));

      const req = controller.expectOne('/api/v1/auth/login');
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual({ email: 'test@test.com', password: 'password' });
      req.flush(response);

      const result = await promise;
      expect(result.requires_2fa).toBe(false);
      expect(result.access_token).toBe(response.access_token);
      expect(getAccessToken()).toBe(response.access_token);
      expect(localStorage.getItem('access_token')).toBe(response.access_token);
      expect(localStorage.getItem('refresh_token')).toBe('refresh-abc');

      const storedUser = JSON.parse(localStorage.getItem('user')!);
      expect(storedUser.email).toBe('test@test.com');
      expect(storedUser.role).toBe('OPERATOR');
    });
  });

  describe('logout', () => {
    it('should clear tokens and navigate to /', () => {
      setAccessToken('some-token');
      localStorage.setItem('access_token', 'some-token');
      localStorage.setItem('refresh_token', 'rf');
      localStorage.setItem('user', JSON.stringify({ id: '1' }));

      service.logout();

      expect(getAccessToken()).toBeNull();
      expect(localStorage.getItem('access_token')).toBeNull();
      expect(localStorage.getItem('refresh_token')).toBeNull();
      expect(localStorage.getItem('user')).toBeNull();
      expect(router.navigate).toHaveBeenCalledWith(['/']);
    });
  });
});
