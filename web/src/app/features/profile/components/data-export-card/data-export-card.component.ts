import { Component, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { catchError, of } from 'rxjs';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import { UserProfileService } from '../../services/user-profile.service';

/** Download the user's personal data (GDPR portability). */
@Component({
  selector: 'app-data-export-card',
  imports: [TranslatePipe],
  templateUrl: './data-export-card.component.html',
  styleUrls: ['./data-export-card.component.scss'],
})
export class DataExportCardComponent {
  private readonly userProfileService = inject(UserProfileService);
  private readonly ts = inject(TranslationService);

  exportDataDownloading = signal(false);
  exportDataError = signal<string | null>(null);

  downloadData(): void {
    this.exportDataDownloading.set(true);
    this.exportDataError.set(null);

    this.userProfileService
      .exportUserData()
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.exportDataError.set(this.ts.translateInstant('profile_page.export_data_error'));
          this.exportDataDownloading.set(false);
          return of(null);
        }),
      )
      .subscribe((res) => {
        if (res) {
          const blob = new Blob([JSON.stringify(res, null, 2)], { type: 'application/json' });
          const url = globalThis.URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'svaes-user-data.json';
          document.body.appendChild(a);
          a.click();
          a.remove();
          globalThis.URL.revokeObjectURL(url);
        }
        this.exportDataDownloading.set(false);
      });
  }
}
