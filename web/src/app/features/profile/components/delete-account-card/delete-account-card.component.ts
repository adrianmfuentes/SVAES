import { FocusInvalidDirective } from '../../../../shared/ui/focus-invalid/focus-invalid.directive';
import { Component, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { catchError, of, EMPTY } from 'rxjs';
import { AuthService } from '../../../../core/services/auth.service';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import { UserProfileService } from '../../services/user-profile.service';
import { ModalComponent } from '../../../../shared/ui/modal/modal.component';

/** Account deletion, including the organisation-owner checks. */
@Component({
  selector: 'app-delete-account-card',
  imports: [FocusInvalidDirective, ModalComponent, ReactiveFormsModule, RouterModule, TranslatePipe],
  templateUrl: './delete-account-card.component.html',
  styleUrls: ['./delete-account-card.component.scss'],
})
export class DeleteAccountCardComponent {
  private readonly userProfileService = inject(UserProfileService);
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly ts = inject(TranslationService);

  deleteAccountForm = this.fb.group({
    password: ['', [Validators.required]],
  });
  showDeleteModal = signal(false);
  deleteAccountDeleting = signal(false);
  deleteAccountError = signal<string | null>(null);
  deleteAccountSuccess = signal(false);
  deleteOrgWarning = signal(false);
  mustTransferFirst = signal(false);
  deleteAccountChecking = signal(false);

  openDeleteModal(): void {
    this.deleteAccountForm.reset();
    this.deleteAccountError.set(null);
    this.deleteAccountSuccess.set(false);
    this.deleteOrgWarning.set(false);
    this.mustTransferFirst.set(false);
    this.deleteAccountChecking.set(true);
    this.showDeleteModal.set(true);

    const orgId = this.authService.getUser()?.organization_id;
    if (!orgId) {
      this.deleteAccountChecking.set(false);
      return;
    }

    this.userProfileService
      .getOrganization(orgId)
      .pipe(
        catchError(() => {
          this.deleteAccountChecking.set(false);
          return of(null);
        }),
      )
      .subscribe((org) => {
        if (org && org.owner_id === this.authService.getUser()?.id) {
          this.userProfileService
            .listOrganizationUsers(orgId)
            .pipe(
              catchError(() => {
                this.deleteAccountChecking.set(false);
                return of([]);
              }),
            )
            .subscribe((members) => {
              if (members.length <= 1) {
                this.deleteOrgWarning.set(true);
              } else {
                this.mustTransferFirst.set(true);
              }
              this.deleteAccountChecking.set(false);
            });
        } else {
          this.deleteAccountChecking.set(false);
        }
      });
  }

  closeDeleteModal(): void {
    if (!this.deleteAccountDeleting()) {
      this.showDeleteModal.set(false);
      this.mustTransferFirst.set(false);
    }
  }

  confirmDeleteAccount(): void {
    if (this.deleteAccountForm.invalid) {
      this.deleteAccountForm.markAllAsTouched();
      return;
    }
    this.deleteAccountDeleting.set(true);
    this.deleteAccountError.set(null);

    const { password } = this.deleteAccountForm.value;
    this.userProfileService
      .deleteAccount(password)
      .pipe(
        catchError((err: HttpErrorResponse) => {
          const status = err.status;
          if (status === 400 || status === 401) {
            this.deleteAccountError.set(
              this.ts.translateInstant('profile_page.delete_account_wrong_password'),
            );
          } else if (status === 403) {
            this.deleteAccountError.set(
              err.error?.detail ?? this.ts.translateInstant('profile_page.delete_account_error'),
            );
          } else {
            this.deleteAccountError.set(
              this.ts.translateInstant('profile_page.delete_account_error'),
            );
          }
          this.deleteAccountDeleting.set(false);
          return EMPTY;
        }),
      )
      .subscribe(() => {
        this.deleteAccountSuccess.set(true);
        this.deleteAccountDeleting.set(false);
        setTimeout(() => {
          this.authService.logout();
        }, 2000);
      });
  }
}
