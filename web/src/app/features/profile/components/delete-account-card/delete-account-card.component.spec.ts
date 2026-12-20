import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { DeleteAccountCardComponent } from './delete-account-card.component';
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

describe('DeleteAccountCardComponent', () => {
  let component: DeleteAccountCardComponent;
  let fixture: ComponentFixture<DeleteAccountCardComponent>;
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
    fixture = TestBed.createComponent(DeleteAccountCardComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl.verify();
    TestBed.resetTestingModule();
  });

  describe('delete account', () => {
    describe('openDeleteModal', () => {
      it('should open modal and not fetch org when user has no org', () => {
        authMock.getUser.mockReturnValue({ id: 'u1' });
        component.openDeleteModal();
        expect(component.showDeleteModal()).toBe(true);
        expect(component.deleteAccountChecking()).toBe(false);
        expect(component.deleteOrgWarning()).toBe(false);
        httpCtrl.expectNone('/api/v1/organizations/org-1');
        authMock.getUser.mockReturnValue({ id: 'u1', organization_id: 'org-1' });
      });

      it('should set org deletion warning when user is sole org owner', () => {
        component.openDeleteModal();
        httpCtrl.expectOne('/api/v1/organizations/org-1').flush({ owner_id: 'u1' });
        httpCtrl.expectOne('/api/v1/organizations/org-1/users').flush([{ id: 'u1' }]);
        expect(component.deleteOrgWarning()).toBe(true);
        expect(component.deleteAccountChecking()).toBe(false);
      });

      it('should NOT set org deletion warning when org has other members', () => {
        component.openDeleteModal();
        httpCtrl.expectOne('/api/v1/organizations/org-1').flush({ owner_id: 'u1' });
        httpCtrl.expectOne('/api/v1/organizations/org-1/users').flush([{ id: 'u1' }, { id: 'u2' }]);
        expect(component.deleteOrgWarning()).toBe(false);
        expect(component.deleteAccountChecking()).toBe(false);
      });

      it('should NOT set warning when user is not the org owner', () => {
        component.openDeleteModal();
        httpCtrl.expectOne('/api/v1/organizations/org-1').flush({ owner_id: 'u2' });
        expect(component.deleteOrgWarning()).toBe(false);
        expect(component.deleteAccountChecking()).toBe(false);
      });

      it('should handle org fetch error gracefully', () => {
        component.openDeleteModal();
        httpCtrl
          .expectOne('/api/v1/organizations/org-1')
          .flush('', { status: 500, statusText: 'Error' });
        expect(component.deleteAccountChecking()).toBe(false);
      });

      it('should handle members fetch error gracefully', () => {
        component.openDeleteModal();
        httpCtrl.expectOne('/api/v1/organizations/org-1').flush({ owner_id: 'u1' });
        httpCtrl
          .expectOne('/api/v1/organizations/org-1/users')
          .flush('', { status: 500, statusText: 'Error' });
        expect(component.deleteAccountChecking()).toBe(false);
      });
    });

    describe('closeDeleteModal', () => {
      it('should close modal when not deleting', () => {
        component.showDeleteModal.set(true);
        component.deleteAccountDeleting.set(false);
        component.closeDeleteModal();
        expect(component.showDeleteModal()).toBe(false);
      });

      it('should not close modal when deleting', () => {
        component.showDeleteModal.set(true);
        component.deleteAccountDeleting.set(true);
        component.closeDeleteModal();
        expect(component.showDeleteModal()).toBe(true);
      });
    });

    describe('confirmDeleteAccount', () => {
      it('should not submit if form is invalid', () => {
        component.deleteAccountForm.setValue({ password: '' });
        component.confirmDeleteAccount();
        httpCtrl.expectNone('/api/v1/users/me/account');
      });

      it('should send DELETE and logout on success', () => {
        component.deleteAccountForm.setValue({ password: 'mypassword' });
        component.confirmDeleteAccount();
        httpCtrl.expectOne('/api/v1/users/me/account').flush({});
        expect(component.deleteAccountSuccess()).toBe(true);
      });

      it('should show wrong password error on 400', () => {
        component.deleteAccountForm.setValue({ password: 'wrong' });
        component.confirmDeleteAccount();
        httpCtrl
          .expectOne('/api/v1/users/me/account')
          .flush({ detail: 'bad' }, { status: 400, statusText: 'Bad Request' });
        expect(component.deleteAccountError()).toBe('profile_page.delete_account_wrong_password');
        expect(component.deleteAccountDeleting()).toBe(false);
      });

      it('should show wrong password error on 401', () => {
        component.deleteAccountForm.setValue({ password: 'wrong' });
        component.confirmDeleteAccount();
        httpCtrl
          .expectOne('/api/v1/users/me/account')
          .flush({}, { status: 401, statusText: 'Unauthorized' });
        expect(component.deleteAccountError()).toBe('profile_page.delete_account_wrong_password');
        expect(component.deleteAccountDeleting()).toBe(false);
      });

      it('should show detail message on 403', () => {
        component.deleteAccountForm.setValue({ password: 'pwd' });
        component.confirmDeleteAccount();
        httpCtrl
          .expectOne('/api/v1/users/me/account')
          .flush({ detail: 'Blocked by policy' }, { status: 403, statusText: 'Forbidden' });
        expect(component.deleteAccountError()).toBe('Blocked by policy');
        expect(component.deleteAccountDeleting()).toBe(false);
      });

      it('should show generic error on 403 without detail', () => {
        component.deleteAccountForm.setValue({ password: 'pwd' });
        component.confirmDeleteAccount();
        httpCtrl
          .expectOne('/api/v1/users/me/account')
          .flush({}, { status: 403, statusText: 'Forbidden' });
        expect(component.deleteAccountError()).toBe('profile_page.delete_account_error');
        expect(component.deleteAccountDeleting()).toBe(false);
      });

      it('should show generic error on 500', () => {
        component.deleteAccountForm.setValue({ password: 'pwd' });
        component.confirmDeleteAccount();
        httpCtrl
          .expectOne('/api/v1/users/me/account')
          .flush('', { status: 500, statusText: 'Error' });
        expect(component.deleteAccountError()).toBe('profile_page.delete_account_error');
        expect(component.deleteAccountDeleting()).toBe(false);
      });
    });
  });

  describe('template rendering', () => {
    it('should warn that the organisation will be deleted', () => {
      component.showDeleteModal.set(true);
      component.deleteOrgWarning.set(true);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.transfer-warning')).not.toBeNull();
    });

    it('should render the plain confirmation', () => {
      component.showDeleteModal.set(true);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.transfer-warning')).toBeNull();
    });

    it('should render the error and success states', () => {
      component.showDeleteModal.set(true);
      component.deleteAccountError.set('wrong password');
      component.deleteAccountSuccess.set(true);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.modal-error')).not.toBeNull();
      expect(fixture.nativeElement.querySelector('.alert-success')).not.toBeNull();
    });
  });
});
