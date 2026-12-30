import { FormControl, FormGroup, Validators } from '@angular/forms';
import { NotificationChannelsService } from './services/notification-channels.service';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { NotificationChannelsComponent } from './notification-channels.component';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { ToastService } from '../../core/services/toast.service';
import { provideRouter } from '@angular/router';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  isAdmin: vi.fn().mockReturnValue(false),
  getUserRole: vi.fn().mockReturnValue('MANAGER'),
  getUser: vi.fn().mockReturnValue({ id: 'u1', organization_id: 'org-abc' }),
};

const toastMock = {
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
};

const mockChannelTypesResponse = {
  channel_types: ['SLACK', 'MS_TEAMS', 'GENERIC'],
  config_schemas: {
    SLACK: {
      webhook_url: { type: 'string', label: 'notification_channels.field.webhook_url', required: true },
    },
    MS_TEAMS: {
      webhook_url: { type: 'string', label: 'notification_channels.field.webhook_url', required: true },
    },
    GENERIC: {
      url: { type: 'string', label: 'notification_channels.field.url', required: true },
      signing_secret: { type: 'string', label: 'notification_channels.field.signing_secret', required: false, sensitive: true },
    },
  },
};

const mockChannel = {
  id: 'ch-1',
  organization_id: 'org-abc',
  channel_type: 'SLACK',
  enabled: true,
  config_data: { webhook_url: 'https://hooks.slack.com/test' },
  configured: true,
  created_at: '2024-01-01T00:00:00Z',
  updated_at: '2024-01-01T00:00:00Z',
};

const loadAllRequests = (httpCtrl: HttpTestingController, channels?: unknown[]) => {
  httpCtrl.expectOne('/api/v1/notifications/channel-types').flush(mockChannelTypesResponse);
  httpCtrl.expectOne('/api/v1/notifications/channels').flush(channels ?? [mockChannel]);
};

describe('NotificationChannelsComponent', () => {
  let component: NotificationChannelsComponent;
  let fixture: ComponentFixture<NotificationChannelsComponent>;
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
        { provide: ToastService, useValue: toastMock },
      ],
    });

    fixture = TestBed.createComponent(NotificationChannelsComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('save', () => {
    beforeEach(() => {
      component.ngOnInit();
      loadAllRequests(httpCtrl);
    });

    it('should POST new channel', () => {
      const form = component.forms['GENERIC'];
      form.controls['url'].setValue('https://example.com/webhook');
      component.save('GENERIC');
      const req = httpCtrl.expectOne('/api/v1/notifications/channels');
      expect(req.request.method).toBe('POST');
      req.flush({ id: 'new-ch' });
      expect(toastMock.success).toHaveBeenCalled();
      loadAllRequests(httpCtrl);
    });

    it('should show error toast on failure', () => {
      component.save('SLACK');
      httpCtrl.expectOne('/api/v1/notifications/channels/ch-1').flush(
        { detail: 'Save failed' },
        { status: 400, statusText: 'Bad Request' }
      );
      expect(toastMock.error).toHaveBeenCalledWith('Save failed');
    });
  });

  describe('sendTest', () => {
    beforeEach(() => {
      component.ngOnInit();
      loadAllRequests(httpCtrl);
    });

    it('should send test notification', () => {
      component.sendTest('SLACK');
      const req = httpCtrl.expectOne('/api/v1/notifications/channels/ch-1/test');
      expect(req.request.method).toBe('POST');
      req.flush({ delivered: true });
      expect(toastMock.success).toHaveBeenCalled();
    });
  });

  describe('disable', () => {
    beforeEach(() => {
      component.ngOnInit();
      loadAllRequests(httpCtrl);
    });

    it('should show error on delete failure and reload', () => {
      component.disable('SLACK');
      httpCtrl.expectOne('/api/v1/notifications/channels/ch-1').flush('', { status: 500, statusText: 'Error' });
      expect(toastMock.error).toHaveBeenCalled();
      loadAllRequests(httpCtrl);
    });
  });

  describe('template rendering', () => {

    it('should render error state', () => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/notifications/channel-types').flush('', { status: 500, statusText: 'Error' });
      fixture.detectChanges();
      const banner = fixture.nativeElement.querySelector('.error-banner');
      expect(banner).toBeTruthy();
      expect(banner.textContent).toContain('notification_channels.loading_error');
    });

    it('explains what is missing instead of doing nothing, on save and on test alike', () => {
      component.forms['SLACK'] = new FormGroup({ webhook_url: new FormControl('', Validators.required) });
      for (const act of [() => component.save('SLACK'), () => component.sendTest('SLACK')]) {
        component.forms['SLACK'].markAsUntouched();
        act();
        expect(component.showError('SLACK', 'webhook_url')).toBe(true);
      }
      component.forms['SLACK'].setValue({ webhook_url: 'https://example.com' });
      component.sendTest('SLACK');
      expect(component.saveFirst()).toBe(true);
    });

    it('pauses a configured channel keeping its settings', () => {
      component.channels.set([
        { id: 'ch-1', channel_type: 'SLACK', enabled: true, configured: true, config_data: { webhook_url: 'u' } } as any,
      ]);
      const update = vi.spyOn(TestBed.inject(NotificationChannelsService), 'updateChannel').mockReturnValue(of(null as any));
      component.togglePause('SLACK');
      expect(update).toHaveBeenCalledWith('ch-1', { channel_type: 'SLACK', enabled: false, config_data: { webhook_url: 'u' } });
    });

    it('should keep every form closed until asked, and open only one at a time', () => {
      fixture.detectChanges();
      loadAllRequests(httpCtrl);
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      const toggles = el.querySelectorAll<HTMLButtonElement>('.channel-toggle');
      expect(el.querySelectorAll('form')).toHaveLength(0);
      toggles[0].click();
      toggles[1].click();
      fixture.detectChanges();
      expect(el.querySelectorAll('form')).toHaveLength(1);
      expect(toggles[1].getAttribute('aria-expanded')).toBe('true');
      expect(toggles[0].getAttribute('aria-expanded')).toBe('false');
    });
  });
});
