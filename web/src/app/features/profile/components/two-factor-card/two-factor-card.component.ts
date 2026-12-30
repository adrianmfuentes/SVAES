import { FocusInvalidDirective } from '../../../../shared/ui/focus-invalid/focus-invalid.directive';
import { Component, inject, model, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { catchError, of } from 'rxjs';
import { AuthService, TotpSetupResponse } from '../../../../core/services/auth.service';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import { UserProfile } from '../../services/user-profile.service';

/** Enrol in, or turn off, TOTP two-factor authentication. */
@Component({
  selector: 'app-two-factor-card',
  imports: [FocusInvalidDirective, ReactiveFormsModule, TranslatePipe],
  templateUrl: './two-factor-card.component.html',
  styleUrls: ['./two-factor-card.component.scss'],
})
export class TwoFactorCardComponent {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly ts = inject(TranslationService);

  readonly profile = model<UserProfile | null>(null);

  totpSetupData = signal<TotpSetupResponse | null>(null);
  totpLoading = signal(false);
  totpError = signal<string | null>(null);
  totpSuccess = signal(false);
  totpEnableForm = this.fb.group({
    code: ['', [Validators.required, Validators.pattern(/^\d{6}$/)]],
  });
  totpDisableForm = this.fb.group({
    code: ['', [Validators.required, Validators.pattern(/^\d{6}$/)]],
  });

  setupTotp(): void {
    this.totpLoading.set(true);
    this.totpError.set(null);
    this.authService
      .setup2fa()
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.totpError.set(
            err.error?.detail ?? this.ts.translateInstant('common.error_occurred'),
          );
          this.totpLoading.set(false);
          return of(null);
        }),
      )
      .subscribe((data) => {
        if (data) this.totpSetupData.set(data);
        this.totpLoading.set(false);
      });
  }

  enableTotp(): void {
    if (this.totpEnableForm.invalid) {
      this.totpEnableForm.markAllAsTouched();
      return;
    }
    this.totpLoading.set(true);
    this.totpError.set(null);
    const { code } = this.totpEnableForm.value;
    this.authService
      .enable2fa(code as string)
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.totpError.set(
            err.error?.detail ?? this.ts.translateInstant('common.error_occurred'),
          );
          this.totpLoading.set(false);
          return of(null);
        }),
      )
      .subscribe((res) => {
        if (res) {
          this.profile.update((p) => (p ? { ...p, totp_enabled: true } : p));
          this.totpSetupData.set(null);
          this.totpEnableForm.reset();
          this.totpSuccess.set(true);
          setTimeout(() => this.totpSuccess.set(false), 3000);
        }
        this.totpLoading.set(false);
      });
  }

  disableTotp(): void {
    if (this.totpDisableForm.invalid) {
      this.totpDisableForm.markAllAsTouched();
      return;
    }
    this.totpLoading.set(true);
    this.totpError.set(null);
    const { code } = this.totpDisableForm.value;
    this.authService
      .disable2fa(code!)
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.totpError.set(
            err.error?.detail ?? this.ts.translateInstant('common.error_occurred'),
          );
          this.totpLoading.set(false);
          return of(null);
        }),
      )
      .subscribe((res) => {
        if (res) {
          this.profile.update((p) => (p ? { ...p, totp_enabled: false } : p));
          this.totpDisableForm.reset();
          this.totpSuccess.set(true);
          setTimeout(() => this.totpSuccess.set(false), 3000);
        }
        this.totpLoading.set(false);
      });
  }
}
