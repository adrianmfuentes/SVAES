import { Component, OnInit, inject, signal } from '@angular/core';
import { catchError, of } from 'rxjs';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import {
  UserNotificationPreferences,
  UserProfileService,
} from '../../services/user-profile.service';

/** Which emails the user wants to receive. */
@Component({
  selector: 'app-notification-prefs-card',
  imports: [TranslatePipe],
  templateUrl: './notification-prefs-card.component.html',
  styleUrls: ['./notification-prefs-card.component.scss'],
})
export class NotificationPrefsCardComponent implements OnInit {
  private readonly userProfileService = inject(UserProfileService);
  private readonly ts = inject(TranslationService);

  notifPrefs = signal<UserNotificationPreferences>({
    release_validated: true,
    release_invalidated: true,
    release_pending_reminder: false,
    weekly_digest: true,
  });
  notifPrefsLoading = signal(true);
  notifPrefsError = signal<string | null>(null);

  ngOnInit(): void {
    this.loadNotifPrefs();
  }

  loadNotifPrefs(): void {
    this.userProfileService
      .getNotificationPreferences()
      .pipe(
        catchError(() => {
          this.notifPrefsLoading.set(false);
          return of(null);
        }),
      )
      .subscribe((prefs) => {
        if (prefs) this.notifPrefs.set(prefs);
        this.notifPrefsLoading.set(false);
      });
  }

  toggleNotifPref(key: keyof UserNotificationPreferences): void {
    const current = this.notifPrefs();
    const newValue = !current[key];
    this.notifPrefs.set({ ...current, [key]: newValue });

    this.userProfileService
      .updateNotificationPreference({ [key]: newValue })
      .pipe(
        catchError(() => {
          this.notifPrefs.set(current);
          this.notifPrefsError.set(this.ts.translateInstant('common.error_saving'));
          setTimeout(() => this.notifPrefsError.set(null), 3000);
          return of(null);
        }),
      )
      .subscribe();
  }
}
