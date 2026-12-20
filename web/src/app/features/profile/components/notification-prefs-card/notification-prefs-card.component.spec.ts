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
  });
});
