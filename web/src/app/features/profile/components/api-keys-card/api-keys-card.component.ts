import { FocusInvalidDirective } from '../../../../shared/ui/focus-invalid/focus-invalid.directive';
import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { catchError, of } from 'rxjs';
import { AuthService } from '../../../../core/services/auth.service';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import { ApiKey, UserProfileService } from '../../services/user-profile.service';
import { DataTableComponent } from '../../../../shared/ui/data-table/data-table.component';

/** Create, copy and revoke the user's API keys. */
@Component({
  selector: 'app-api-keys-card',
  imports: [FocusInvalidDirective, DataTableComponent, DatePipe, ReactiveFormsModule, TranslatePipe],
  templateUrl: './api-keys-card.component.html',
  styleUrls: ['./api-keys-card.component.scss'],
})
export class ApiKeysCardComponent implements OnInit {
  private readonly userProfileService = inject(UserProfileService);
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly ts = inject(TranslationService);

  apiKeys = signal<ApiKey[]>([]);
  keysLoading = signal(true);
  newKeyValue = signal<string | null>(null);
  keyCopied = signal(false);
  keyCreating = signal(false);
  keyCreateError = signal<string | null>(null);
  keyForm = this.fb.group({
    name: ['', [Validators.required, Validators.maxLength(100)]],
    expires_in_days: [null as number | null],
  });

  ngOnInit(): void {
    const userId = this.authService.getUser()?.id;
    if (userId) {
      this.userProfileService
        .listApiKeys(userId)
        .pipe(catchError(() => of([] as ApiKey[])))
        .subscribe((keys) => {
          this.apiKeys.set(keys);
          this.keysLoading.set(false);
        });
    } else {
      this.keysLoading.set(false);
    }
  }

  createKey(): void {
    if (this.keyForm.invalid) {
      this.keyForm.markAllAsTouched();
      return;
    }
    const userId = this.authService.getUser()?.id;
    if (!userId) return;
    this.keyCreating.set(true);
    this.keyCreateError.set(null);
    this.newKeyValue.set(null);
    const { name, expires_in_days } = this.keyForm.value;
    const body: Record<string, unknown> = { name };
    if (expires_in_days) body['expires_in_days'] = expires_in_days;

    this.userProfileService
      .createApiKey(userId, body)
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.keyCreateError.set(
            err.error?.detail ?? this.ts.translateInstant('common.error_occurred'),
          );
          this.keyCreating.set(false);
          return of(null);
        }),
      )
      .subscribe((res) => {
        if (res) {
          this.newKeyValue.set(res.key ?? null);
          this.apiKeys.update((keys) => [res, ...keys]);
          this.keyForm.reset();
        }
        this.keyCreating.set(false);
      });
  }

  revokeKey(keyId: string): void {
    const userId = this.authService.getUser()?.id;
    if (!userId) return;
    this.userProfileService
      .revokeApiKey(userId, keyId)
      .pipe(catchError(() => of(null)))
      .subscribe(() => {
        this.apiKeys.update((keys) => keys.filter((k) => k.id !== keyId));
        if (this.newKeyValue()) this.newKeyValue.set(null);
      });
  }

  copyKey(): void {
    const key = this.newKeyValue();
    if (!key) return;
    const markCopied = () => {
      this.keyCopied.set(true);
      setTimeout(() => this.keyCopied.set(false), 2000);
    };
    if (navigator.clipboard) {
      navigator.clipboard
        .writeText(key)
        .then(markCopied)
        .catch(() => this.fallbackCopy(key, markCopied));
    } else {
      this.fallbackCopy(key, markCopied);
    }
  }

  private fallbackCopy(text: string, onSuccess: () => void): void {
    const el = document.createElement('textarea');
    el.value = text;
    el.style.cssText = 'position:fixed;opacity:0;top:0;left:0';
    document.body.appendChild(el);
    el.focus();
    el.select();
    Promise.resolve()
      .then(() => navigator.clipboard.writeText(text))
      .then(() => onSuccess())
      .catch(() => onSuccess());
    el.remove();
  }
}
