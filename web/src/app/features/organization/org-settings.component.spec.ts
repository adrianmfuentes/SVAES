import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { OrgSettingsComponent } from './org-settings.component';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

interface MockUser {
  id: string;
  email: string;
  display_name: string;
  role: 'OPERATOR' | 'ADMIN' | 'MANAGER';
  organization_id?: string;
  is_active: boolean;
}

const createMockAuthService = (user: MockUser | null) => {
  return {
    getUser: vi.fn(() => user),
    getUserRole: vi.fn(() => user?.role ?? ''),
    logout: vi.fn(),
  };
};

const mockMembers: MockUser[] = [
  { id: 'user-1', email: 'admin@test.com', display_name: 'Admin User', role: 'MANAGER', is_active: true },
  { id: 'user-2', email: 'op@test.com', display_name: 'Operator User', role: 'OPERATOR', is_active: true },
  { id: 'user-3', email: 'op2@test.com', display_name: 'Operator User 2', role: 'OPERATOR', is_active: true },
  { id: 'user-4', email: 'orgadmin@test.com', display_name: 'Org Admin', role: 'ADMIN', is_active: true },
];

describe('OrgSettingsComponent', () => {
  let component: OrgSettingsComponent;
  let fixture: ComponentFixture<OrgSettingsComponent>;
  let httpCtrl: HttpTestingController;
  let authService: ReturnType<typeof createMockAuthService>;

  const userWithOrg: MockUser = {
    id: 'user-1',
    email: 'admin@test.com',
    display_name: 'Admin User',
    role: 'MANAGER',
    organization_id: 'org-1',
    is_active: true,
  };

  beforeEach(() => {
    authService = createMockAuthService(userWithOrg);

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: authService },
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    fixture = TestBed.createComponent(OrgSettingsComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('invite modal', () => {

    it('should handle invite error', () => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/users').flush([]);

      component.inviteEmail = 'bad@test.com';
      component.sendInvite();

      httpCtrl.expectOne('/api/v1/organizations/org-1/users/invite').flush(
        { detail: 'Invite failed' },
        { status: 400, statusText: 'Bad Request' }
      );
      fixture.detectChanges();

      expect(component.inviteError()).toBe('Invite failed');
      expect(component.inviting()).toBe(false);
    });
  });

  describe('remove member', () => {
    beforeEach(() => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/users').flush(mockMembers);
    });

    it('should handle generic error on 500', () => {
      const operator = mockMembers[1];
      component.confirmRemoveMember(operator);
      component.removeMember();

      httpCtrl.expectOne(`/api/v1/organizations/org-1/users/${operator.id}`).flush('', { status: 500, statusText: 'Error' });
      fixture.detectChanges();

      expect(component.removing()).toBe(false);
      expect(component.removeError()).toBe('org_settings.remove_member_error');
    });
  });

  describe('transfer ownership', () => {

    it('should handle transfer error', () => {
      fixture.detectChanges();
      httpCtrl.expectOne('/api/v1/organizations/org-1/users').flush([]);

      component.transferTargetId = 'user-2';
      component.confirmTransfer();

      httpCtrl.expectOne('/api/v1/organizations/org-1/transfer-ownership').flush(
        { detail: 'Transfer failed' },
        { status: 400, statusText: 'Bad Request' }
      );

      expect(component.transferError()).toBe('Transfer failed');
      expect(component.transferring()).toBe(false);
    });
  });
});
