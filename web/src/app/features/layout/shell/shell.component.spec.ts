import { TestBed, ComponentFixture } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AuthService, MyOrganization } from '../../../core/services/auth.service';
import { TranslationService } from '../../../core/i18n/translation.service';
import { ShellComponent } from './shell.component';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

describe('ShellComponent', () => {
  let fixture: ComponentFixture<ShellComponent>;
  let component: ShellComponent;
  let authServiceMock: {
    isAdmin: ReturnType<typeof vi.fn>;
    logout: ReturnType<typeof vi.fn>;
    getUser: ReturnType<typeof vi.fn>;
    getUserRole: ReturnType<typeof vi.fn>;
    getOrganization: ReturnType<typeof vi.fn>;
    getMyOrganizations: ReturnType<typeof vi.fn>;
    switchOrganization: ReturnType<typeof vi.fn>;
  };

  const createFixture = () => {
    fixture?.destroy();
    fixture = TestBed.createComponent(ShellComponent);
    component = fixture.componentInstance;
  };

  beforeEach(async () => {
    vi.clearAllMocks();
    authServiceMock = {
      isAdmin: vi.fn().mockReturnValue(false),
      logout: vi.fn(),
      getUser: vi.fn().mockReturnValue({ id: 'u1', email: 'test@test.com', display_name: 'Test', organization_id: 'org-1' }),
      getUserRole: vi.fn().mockReturnValue('ADMIN'),
      getOrganization: vi.fn().mockReturnValue(of({ id: 'org-1', name: 'Test Org', slug: 'test-org' })),
      getMyOrganizations: vi.fn().mockReturnValue(of([{ organization_id: 'org-1', name: 'Test Org', slug: 'test-org', role: 'ADMIN', is_active: true }])),
      switchOrganization: vi.fn().mockReturnValue(of({})),
    };

    await TestBed.configureTestingModule({
      imports: [ShellComponent],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: authServiceMock },
        { provide: TranslationService, useValue: tsMock },
      ],
    }).compileComponents();

    createFixture();
    fixture.detectChanges();
  });

  describe('navigation', () => {
    const groups = () => component.navGroups.map((g) => [g.id, g.items.map((i) => i.path.replace('/app/', ''))]);

    it('groups a manager menu by task, with the profile outside the groups', () => {
      authServiceMock.getUserRole.mockReturnValue('MANAGER');
      expect(groups()).toEqual([
        ['work', ['dashboard', 'releases', 'projects']],
        ['verification', ['profiles', 'connectors']],
        ['organization', ['org-settings', 'notification-channels']],
      ]);
    });
  });

  describe('ngOnInit', () => {

    it('should fall back to org lookup when no active organization is found', () => {
      authServiceMock.getMyOrganizations.mockReturnValue(
        of([{ organization_id: 'org-2', name: 'Other Org', slug: 'other-org', role: 'ADMIN', is_active: false }] as MyOrganization[]),
      );
      createFixture();
      fixture.detectChanges();
      expect(authServiceMock.getOrganization).toHaveBeenCalledWith('org-1');
      expect(component.orgName()).toBe('Test Org');
    });
  });

  describe('switchOrganization', () => {
    const org: MyOrganization = { organization_id: 'org-2', name: 'Other Org', slug: 'other-org', role: 'ADMIN', is_active: false };

    it('should set switchOrgError on failure', () => {
      authServiceMock.switchOrganization.mockReturnValue(throwError(() => new Error('fail')));
      component.switchOrganization(org);
      expect(component.switchingOrg()).toBe(false);
      expect(component.switchOrgError()).toBe('shell.switch_org_error');
    });
  });

  describe('onEscape', () => {
    it('should close sidebar and org menu', () => {
      component.sidebarOpen = true;
      component.orgMenuOpen.set(true);
      component.onEscape();
      expect(component.sidebarOpen).toBe(false);
      expect(component.orgMenuOpen()).toBe(false);
    });
  });

  describe('logout', () => {
    it('should ask for confirmation before closing the session', () => {
      const el: HTMLElement = fixture.nativeElement;
      el.querySelector<HTMLButtonElement>('.sidebar-logout')!.click();
      fixture.detectChanges();
      expect(el.querySelector('app-confirm-dialog')).toBeTruthy();
      expect(authServiceMock.logout).not.toHaveBeenCalled();

      el.querySelector<HTMLButtonElement>('app-confirm-dialog .btn-secondary')!.click();
      fixture.detectChanges();
      expect(el.querySelector('app-confirm-dialog')).toBeNull();
      expect(authServiceMock.logout).not.toHaveBeenCalled();
    });
  });
});
