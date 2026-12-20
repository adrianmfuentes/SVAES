import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { ApiKeysCardComponent } from './api-keys-card.component';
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

describe('ApiKeysCardComponent', () => {
  let component: ApiKeysCardComponent;
  let fixture: ComponentFixture<ApiKeysCardComponent>;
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
    fixture = TestBed.createComponent(ApiKeysCardComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl.verify();
    TestBed.resetTestingModule();
  });

  describe('createKey / revokeKey', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/u1/api-keys').flush([]);
    });

    it('createKey should POST and reveal the key value', () => {
      component.keyForm.setValue({ name: 'My Key', expires_in_days: null });
      component.createKey();
      httpCtrl
        .expectOne('/api/v1/users/u1/api-keys')
        .flush({ id: 'k1', name: 'My Key', key: 'secret-key-value' });
      expect(component.newKeyValue()).toBe('secret-key-value');
      expect(component.apiKeys()).toHaveLength(1);
    });

    it('revokeKey should DELETE and remove from list', () => {
      component.apiKeys.set([
        {
          id: 'k1',
          name: 'Key1',
          prefix: 'abc',
          is_active: true,
          expires_at: null,
          created_at: '2025-01-01T00:00:00Z',
          last_used_at: null,
        },
      ]);
      component.revokeKey('k1');
      httpCtrl.expectOne('/api/v1/users/u1/api-keys/k1').flush({});
      expect(component.apiKeys()).toHaveLength(0);
    });
  });

  describe('createKey error path', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/u1/api-keys').flush([]);
    });

    it('should set keyCreateError on failure', () => {
      component.keyForm.setValue({ name: 'Bad Key', expires_in_days: null });
      component.createKey();
      httpCtrl
        .expectOne('/api/v1/users/u1/api-keys')
        .flush({ detail: 'Key limit exceeded' }, { status: 422, statusText: 'Unprocessable' });
      expect(component.keyCreateError()).toBe('Key limit exceeded');
      expect(component.keyCreating()).toBe(false);
    });
  });

  describe('createKey edge cases', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/u1/api-keys').flush([]);
    });

    it('should not submit if keyForm is invalid', () => {
      component.keyForm.setValue({ name: '', expires_in_days: null });
      component.createKey();
      httpCtrl.expectNone('/api/v1/users/u1/api-keys');
    });

    it('should include expires_in_days in body when set', () => {
      component.keyForm.setValue({ name: 'Expiring Key', expires_in_days: 30 });
      component.createKey();
      const req = httpCtrl.expectOne('/api/v1/users/u1/api-keys');
      expect(req.request.body).toMatchObject({ name: 'Expiring Key', expires_in_days: 30 });
      req.flush({ id: 'k2', name: 'Expiring Key', key: 'new-secret' });
      expect(component.newKeyValue()).toBe('new-secret');
    });

    it('should do nothing when no userId on createKey', () => {
      authMock.getUser.mockReturnValue(null);
      component.keyForm.setValue({ name: 'Key', expires_in_days: null });
      component.createKey();
      httpCtrl.expectNone('/api/v1/users/u1/api-keys');
      authMock.getUser.mockReturnValue({ id: 'u1', organization_id: 'org-1' });
    });
  });

  describe('revokeKey edge cases', () => {
    beforeEach(() => {
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/users/u1/api-keys').flush([]);
    });

    it('should clear newKeyValue when revoking', () => {
      component.apiKeys.set([
        {
          id: 'k1',
          name: 'Key1',
          prefix: 'abc',
          is_active: true,
          expires_at: null,
          created_at: '2025-01-01T00:00:00Z',
          last_used_at: null,
        },
      ]);
      component.newKeyValue.set('some-raw-key');
      component.revokeKey('k1');
      httpCtrl.expectOne('/api/v1/users/u1/api-keys/k1').flush({});
      expect(component.newKeyValue()).toBeNull();
    });

    it('should do nothing when no userId on revokeKey', () => {
      authMock.getUser.mockReturnValue(null);
      component.revokeKey('k1');
      httpCtrl.expectNone('/api/v1/users/u1/api-keys/k1');
      authMock.getUser.mockReturnValue({ id: 'u1', organization_id: 'org-1' });
    });
  });

  describe('copyKey', () => {
    afterEach(() => vi.unstubAllGlobals());

    it('should do nothing when no key present', () => {
      const writeText = vi.fn();
      vi.stubGlobal('navigator', { clipboard: { writeText } });
      component.newKeyValue.set(null);
      component.copyKey();
      expect(writeText).not.toHaveBeenCalled();
    });

    it('should copy key to clipboard and set keyCopied', async () => {
      const writeText = vi.fn().mockResolvedValue(undefined);
      vi.stubGlobal('navigator', { clipboard: { writeText } });
      component.newKeyValue.set('the-raw-api-key');
      component.copyKey();
      expect(writeText).toHaveBeenCalledWith('the-raw-api-key');
      await writeText.mock.results[0].value;
      expect(component.keyCopied()).toBe(true);
    });
  });

  describe('template rendering', () => {
    it('should render the skeleton, the empty state and the table with a new key', () => {
      fixture.detectChanges();
      const request = httpCtrl.expectOne('/api/v1/users/u1/api-keys');
      expect(fixture.nativeElement.querySelector('.skeleton-list')).not.toBeNull();
      request.flush([]);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.empty-keys')).not.toBeNull();
      component.apiKeys.set([
        {
          id: 'k1',
          name: 'Key',
          prefix: 'abc',
          is_active: true,
          expires_at: '2026-01-01T00:00:00Z',
          created_at: '2025-01-01T00:00:00Z',
          last_used_at: null,
        },
      ]);
      component.newKeyValue.set('raw-key-value');
      component.keyCreateError.set('key error');
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.data-table')).not.toBeNull();
      expect(fixture.nativeElement.querySelector('.new-key-value').textContent).toContain(
        'raw-key-value',
      );
    });
  });
});
