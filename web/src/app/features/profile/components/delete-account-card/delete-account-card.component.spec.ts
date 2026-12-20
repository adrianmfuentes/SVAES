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

      it('should handle members fetch error gracefully', () => {
        component.openDeleteModal();
        httpCtrl.expectOne('/api/v1/organizations/org-1').flush({ owner_id: 'u1' });
        httpCtrl
          .expectOne('/api/v1/organizations/org-1/users')
          .flush('', { status: 500, statusText: 'Error' });
        expect(component.deleteAccountChecking()).toBe(false);
      });
    });

    describe('confirmDeleteAccount', () => {

      it('should send DELETE and logout on success', () => {
        component.deleteAccountForm.setValue({ password: 'mypassword' });
        component.confirmDeleteAccount();
        httpCtrl.expectOne('/api/v1/users/me/account').flush({});
        expect(component.deleteAccountSuccess()).toBe(true);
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
    });
  });

  describe('template rendering', () => {
    it('should warn that the organisation will be deleted', () => {
      component.showDeleteModal.set(true);
      component.deleteOrgWarning.set(true);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('.transfer-warning')).not.toBeNull();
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
