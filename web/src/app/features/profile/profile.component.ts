import { FocusInvalidDirective } from '../../shared/ui/focus-invalid/focus-invalid.directive';
import { Component, inject, OnInit, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { catchError, of } from 'rxjs';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { UserProfile, UserProfileService } from './services/user-profile.service';
import { TwoFactorCardComponent } from './components/two-factor-card/two-factor-card.component';
import { ApiKeysCardComponent } from './components/api-keys-card/api-keys-card.component';
import { NotificationPrefsCardComponent } from './components/notification-prefs-card/notification-prefs-card.component';
import { DataExportCardComponent } from './components/data-export-card/data-export-card.component';
import { DeleteAccountCardComponent } from './components/delete-account-card/delete-account-card.component';

@Component({
  selector: 'app-profile',
  standalone: true,
  imports: [FocusInvalidDirective, 
    ReactiveFormsModule,
    TranslatePipe,
    TwoFactorCardComponent,
    ApiKeysCardComponent,
    NotificationPrefsCardComponent,
    DataExportCardComponent,
    DeleteAccountCardComponent,
  ],
  templateUrl: './profile.component.html',
  styleUrls: ['./profile.component.scss'],
})
export class ProfileComponent implements OnInit {
  private readonly userProfileService = inject(UserProfileService);
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly ts = inject(TranslationService);

  profile = signal<UserProfile | null>(null);
  loading = signal(true);

  nameSaving = signal(false);
  nameSaved = signal(false);
  nameSaveError = signal<string | null>(null);

  pwSaving = signal(false);
  pwSaved = signal(false);
  pwSaveError = signal<string | null>(null);

  hasOrg = signal(!!this.authService.getUser()?.organization_id);
  isAdmin = signal(this.authService.getUserRole() === 'ADMIN');
  orgCreating = signal(false);
  orgCreated = signal(false);
  orgError = signal<string | null>(null);

  orgForm = this.fb.group({
    name: ['', [Validators.required, Validators.minLength(1), Validators.maxLength(100)]],
    slug: [
      '',
      [
        Validators.required,
        Validators.minLength(1),
        Validators.maxLength(50),
        Validators.pattern(/^[a-z0-9-]+$/),
      ],
    ],
  });

  nameForm = this.fb.group({
    display_name: ['', [Validators.required, Validators.minLength(1), Validators.maxLength(100)]],
  });

  pwForm = this.fb.group(
    {
      current_password: ['', [Validators.required]],
      new_password: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(255)]],
      confirm_password: ['', [Validators.required]],
    },
    { validators: this.passwordsMatch },
  );

  ngOnInit(): void {
    this.userProfileService
      .getMe()
      .pipe(catchError(() => of(null)))
      .subscribe((user) => {
        this.profile.set(user);
        if (user) {
          this.nameForm.patchValue({ display_name: user.display_name });
        }
        this.loading.set(false);
      });
  }

  saveName(): void {
    if (this.nameForm.invalid) {
      this.nameForm.markAllAsTouched();
      return;
    }
    this.nameSaving.set(true);
    this.nameSaved.set(false);
    this.nameSaveError.set(null);
    this.userProfileService
      .updateMe(this.nameForm.value)
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.nameSaveError.set(
            err.error?.detail ?? this.ts.translateInstant('common.error_saving'),
          );
          this.nameSaving.set(false);
          return of(null);
        }),
      )
      .subscribe((user) => {
        if (user) {
          this.profile.update((p) => (p ? { ...p, display_name: user.display_name } : p));
          this.nameSaved.set(true);
          setTimeout(() => this.nameSaved.set(false), 3000);
        }
        this.nameSaving.set(false);
      });
  }

  savePassword(): void {
    if (this.pwForm.invalid) {
      this.pwForm.markAllAsTouched();
      return;
    }
    this.pwSaving.set(true);
    this.pwSaved.set(false);
    this.pwSaveError.set(null);
    const { current_password, new_password, confirm_password } = this.pwForm.value;
    this.userProfileService
      .changePassword({ current_password, new_password, confirm_password })
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.pwSaveError.set(
            err.error?.detail ?? this.ts.translateInstant('profile_page.password_error'),
          );
          this.pwSaving.set(false);
          return of(null);
        }),
      )
      .subscribe((res) => {
        if (res !== null) {
          this.pwSaved.set(true);
          this.pwForm.reset();
          setTimeout(() => this.pwSaved.set(false), 3000);
        }
        this.pwSaving.set(false);
      });
  }

  autoSlug(): void {
    const name = this.orgForm.get('name')?.value ?? '';
    const slug = name
      .toLowerCase()
      .trim()
      .replace(/\s+/g, '-')
      .replace(/[^a-z0-9-]/g, '')
      .replace(/-+/g, '-')
      .replace(/^-|-$/g, '');
    this.orgForm.patchValue({ slug }, { emitEvent: false });
  }

  createOrg(): void {
    if (this.orgForm.invalid) {
      this.orgForm.markAllAsTouched();
      return;
    }
    this.orgCreating.set(true);
    this.orgError.set(null);
    this.userProfileService
      .createOrganization(this.orgForm.value)
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.orgError.set(
            err.error?.detail ?? this.ts.translateInstant('profile_page.error.creating_org'),
          );
          this.orgCreating.set(false);
          return of(null);
        }),
      )
      .subscribe((org) => {
        if (org) {
          this.orgCreated.set(true);
        }
        this.orgCreating.set(false);
      });
  }

  relogin(): void {
    this.authService.logout();
  }

  private passwordsMatch(group: import('@angular/forms').AbstractControl) {
    const pw = group.get('new_password')?.value;
    const confirm = group.get('confirm_password')?.value;
    return pw && confirm && pw !== confirm ? { mismatch: true } : null;
  }

  roleLabel(role: string): string {
    const map: Record<string, string> = {
      ADMIN: this.ts.translateInstant('profile_page.role_admin'),
      MANAGER: this.ts.translateInstant('profile_page.role_manager'),
      OPERATOR: this.ts.translateInstant('profile_page.role_operator'),
    };
    return map[role] ?? role;
  }
}
