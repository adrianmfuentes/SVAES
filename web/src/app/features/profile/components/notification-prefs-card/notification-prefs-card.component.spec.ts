import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { NotificationPrefsCardComponent } from './notification-prefs-card.component';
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

const mockNotifPrefs = {
  release_validated: true,
  release_invalidated: true,
  release_pending_reminder: false,
  weekly_digest: true,
};

describe('NotificationPrefsCardComponent', () => {
  let component: NotificationPrefsCardComponent;
  let fixture: ComponentFixture<NotificationPrefsCardComponent>;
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
    fixture = TestBed.createComponent(NotificationPrefsCardComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl.verify();
    TestBed.resetTestingModule();
  });

  describe('notificationPreferences', () => {
    beforeEach(() => {
      component.notifPrefsLoading.set(false);
    });

    it('should load preferences on init', () => {
      component.loadNotifPrefs();
      const req = httpCtrl.expectOne('/api/v1/notifications/preferences');
      expect(req.request.method).toBe('GET');
      req.flush(mockNotifPrefs);
      expect(component.notifPrefs()).toEqual(mockNotifPrefs);
      expect(component.notifPrefsLoading()).toBe(false);
    });

    it('should toggle release_validated and send PATCH', () => {
      component.notifPrefs.set({ ...mockNotifPrefs, release_validated: true });
      component.toggleNotifPref('release_validated');
      const req = httpCtrl.expectOne('/api/v1/notifications/preferences');
      expect(req.request.method).toBe('PATCH');
      expect(req.request.body).toEqual({ release_validated: false });
      req.flush({});
      expect(component.notifPrefs().release_validated).toBe(false);
    });

    it('should toggle release_invalidated and send PATCH', () => {
      component.notifPrefs.set({ ...mockNotifPrefs, release_invalidated: false });
      component.toggleNotifPref('release_invalidated');
      const req = httpCtrl.expectOne('/api/v1/notifications/preferences');
      expect(req.request.body).toEqual({ release_invalidated: true });
      req.flush({});
      expect(component.notifPrefs().release_invalidated).toBe(true);
    });

    it('should toggle release_pending_reminder and send PATCH', () => {
      component.notifPrefs.set({ ...mockNotifPrefs, release_pending_reminder: false });
      component.toggleNotifPref('release_pending_reminder');
      const req = httpCtrl.expectOne('/api/v1/notifications/preferences');
      expect(req.request.body).toEqual({ release_pending_reminder: true });
      req.flush({});
      expect(component.notifPrefs().release_pending_reminder).toBe(true);
    });

    it('should toggle weekly_digest and send PATCH', () => {
      component.notifPrefs.set({ ...mockNotifPrefs, weekly_digest: true });
      component.toggleNotifPref('weekly_digest');
      const req = httpCtrl.expectOne('/api/v1/notifications/preferences');
      expect(req.request.body).toEqual({ weekly_digest: false });
      req.flush({});
      expect(component.notifPrefs().weekly_digest).toBe(false);
    });

    it('should revert on PATCH error and show error message', () => {
      const original = { ...mockNotifPrefs, release_validated: true };
      component.notifPrefs.set(original);
      component.toggleNotifPref('release_validated');
      httpCtrl
        .expectOne('/api/v1/notifications/preferences')
        .flush({ detail: 'Server error' }, { status: 500, statusText: 'Internal Server Error' });
      expect(component.notifPrefs()).toEqual(original);
      expect(component.notifPrefsError()).toBe('common.error_saving');
    });

    it('should handle load error gracefully', () => {
      component.loadNotifPrefs();
      httpCtrl
        .expectOne('/api/v1/notifications/preferences')
        .flush('', { status: 500, statusText: 'Error' });
      expect(component.notifPrefs()).toEqual(mockNotifPrefs);
      expect(component.notifPrefsLoading()).toBe(false);
    });
  });
});
