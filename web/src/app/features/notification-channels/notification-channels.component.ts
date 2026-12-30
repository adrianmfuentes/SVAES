import { FocusInvalidDirective } from '../../shared/ui/focus-invalid/focus-invalid.directive';
import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ToastService } from '../../core/services/toast.service';
import { catchError, of } from 'rxjs';
import { ModalComponent } from '../../shared/ui/modal/modal.component';
import {
  ConfigSchemaField,
  NotificationChannel,
  NotificationChannelsService,
} from './services/notification-channels.service';

// EMAIL se gestiona por usuario en la página de perfil (preferencias de notificación);
// aquí solo viven los canales de equipo, que empujan a un webhook saliente compartido.
const OUTBOUND_TYPES = ['SLACK', 'MS_TEAMS', 'GENERIC'];

@Component({
  selector: 'app-notification-channels',
  standalone: true,
  imports: [FocusInvalidDirective, ModalComponent, CommonModule, ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './notification-channels.component.html',
  styleUrls: ['./notification-channels.component.scss'],
})
export class NotificationChannelsComponent implements OnInit {
  private readonly notificationChannelsService = inject(NotificationChannelsService);
  private readonly authService = inject(AuthService);
  private readonly fb = inject(FormBuilder);
  private readonly ts = inject(TranslationService);
  private readonly toast = inject(ToastService);

  readonly canManage = this.authService.getUserRole() === 'MANAGER' || this.authService.getUserRole() === 'ADMIN';
  readonly outboundTypes = OUTBOUND_TYPES;

  loading = signal(true);
  error = signal<string | null>(null);
  channels = signal<NotificationChannel[]>([]);
  configSchemas = signal<Record<string, Record<string, ConfigSchemaField>>>({});
  saving = signal<string | null>(null);
  testing = signal<string | null>(null);
  deleting = signal<string | null>(null);

  forms: Record<string, FormGroup> = {};

  /** Channel whose settings dialog is open. */
  openType = signal<string | null>(null);

  /** Channel whose deletion is waiting for a second click. */
  confirmingDelete = signal<string | null>(null);

  /** Set when a test was asked for with settings that are not saved yet. */
  saveFirst = signal(false);

  ngOnInit(): void {
    this.loadAll();
  }

  private loadAll(): void {
    this.loading.set(true);
    this.error.set(null);
    this.notificationChannelsService.getChannelTypes().pipe(
      catchError(() => { this.error.set(this.ts.translateInstant('notification_channels.loading_error')); return of(null); })
    ).subscribe(schemaRes => {
      if (!schemaRes) { this.loading.set(false); return; }
      this.configSchemas.set(schemaRes.config_schemas);
      this.notificationChannelsService.getChannels().pipe(
        catchError(() => { this.error.set(this.ts.translateInstant('notification_channels.loading_error')); return of([] as NotificationChannel[]); })
      ).subscribe(channels => {
        this.channels.set(channels);
        this.buildForms();
        this.loading.set(false);
      });
    });
  }

  private buildForms(): void {
    for (const type of this.outboundTypes) {
      const channel = this.channelFor(type);
      const schema = this.configSchemas()[type] ?? {};
      const controls: Record<string, unknown> = {
        // A newly saved channel starts sending; pausing is done from its card.
        enabled: [channel?.enabled ?? true],
      };
      for (const [field, def] of Object.entries(schema)) {
        const currentValue = (channel?.config_data?.[field] as string) ?? '';
        controls[field] = [currentValue, def.required ? [Validators.required] : []];
      }
      this.forms[type] = this.fb.group(controls);
      if (!this.canManage) {
        this.forms[type].disable();
      }
    }
  }

  toggleOpen(type: string): void {
    this.confirmingDelete.set(null);
    this.saveFirst.set(false);
    this.openType.update((open) => (open === type ? null : type));
  }

  requestDelete(type: string): void {
    if (this.confirmingDelete() !== type) {
      this.confirmingDelete.set(type);
      return;
    }
    this.confirmingDelete.set(null);
    this.disable(type);
  }

  monogram(type: string): string {
    return ({ SLACK: 'SL', MS_TEAMS: 'MT' } as Record<string, string>)[type] ?? '{ }';
  }

  statusKey(type: string): string {
    const channel = this.channelFor(type);
    if (!channel?.configured) return 'notification_channels.not_configured';
    return channel.enabled ? 'notification_channels.configured' : 'notification_channels.paused';
  }

  channelFor(type: string): NotificationChannel | undefined {
    return this.channels().find(c => c.channel_type === type);
  }

  schemaFields(type: string): [string, ConfigSchemaField][] {
    return Object.entries(this.configSchemas()[type] ?? {});
  }

  save(type: string): void {
    const form = this.forms[type];
    if (!form) return;
    if (form.invalid) { this.revealErrors(type); return; }
    this.saveFirst.set(false);
    this.saving.set(type);
    const { enabled, ...configData } = form.getRawValue();
    const existing = this.channelFor(type);
    const body = { channel_type: type, enabled: !!enabled, config_data: configData };
    const req = existing?.configured
      ? this.notificationChannelsService.updateChannel(existing.id, body)
      : this.notificationChannelsService.createChannel(body);
    req.pipe(
      catchError((err: HttpErrorResponse) => {
        this.toast.error(err.error?.detail ?? this.ts.translateInstant('notification_channels.saving_error'));
        this.saving.set(null);
        return of(null);
      })
    ).subscribe(result => {
      if (result) {
        this.toast.success(this.ts.translateInstant('notification_channels.saved'));
        this.openType.set(null);
        this.loadAll();
      }
      this.saving.set(null);
    });
  }

  /** Stops or resumes the alerts of a configured channel without losing its settings. */
  togglePause(type: string): void {
    const channel = this.channelFor(type);
    if (!channel?.configured) return;
    this.saving.set(type);
    const body = { channel_type: type, enabled: !channel.enabled, config_data: channel.config_data };
    this.notificationChannelsService.updateChannel(channel.id, body).pipe(
      catchError((err: HttpErrorResponse) => {
        this.toast.error(err.error?.detail ?? this.ts.translateInstant('notification_channels.saving_error'));
        return of(null);
      })
    ).subscribe(result => {
      this.saving.set(null);
      if (result) this.loadAll();
    });
  }

  showError(type: string, field: string): boolean {
    const control = this.forms[type]?.get(field);
    return !!control && control.invalid && control.touched;
  }

  /** Marks the empty fields and takes the user to the first one. */
  private revealErrors(type: string): void {
    const form = this.forms[type];
    form.markAllAsTouched();
    const field = Object.keys(form.controls).find(key => form.controls[key].invalid);
    document.getElementById(`${type}-${field}`)?.focus();
  }

  /** Same checks as saving, plus a reminder: the test uses the saved settings. */
  sendTest(type: string): void {
    const form = this.forms[type];
    if (form?.invalid) { this.revealErrors(type); return; }
    const existing = this.channelFor(type);
    this.saveFirst.set(!existing?.id || !!form?.dirty);
    if (!existing?.id || this.saveFirst()) return;
    this.testing.set(type);
    this.notificationChannelsService.testChannel(existing.id).pipe(
      catchError((err: HttpErrorResponse) => {
        this.toast.error(err.error?.detail ?? this.ts.translateInstant('notification_channels.test_error'));
        this.testing.set(null);
        return of(null);
      })
    ).subscribe(result => {
      if (result) {
        if (result.delivered) {
          this.toast.success(this.ts.translateInstant('notification_channels.test_delivered'));
        } else {
          this.toast.warning(this.ts.translateInstant('notification_channels.test_failed'));
        }
      }
      this.testing.set(null);
    });
  }

  disable(type: string): void {
    const existing = this.channelFor(type);
    if (!existing?.id) return;
    this.deleting.set(type);
    this.openType.set(null);
    this.notificationChannelsService.deleteChannel(existing.id).pipe(
      catchError(() => {
        this.toast.error(this.ts.translateInstant('notification_channels.deleting_error'));
        this.deleting.set(null);
        return of(null);
      })
    ).subscribe(() => {
      this.deleting.set(null);
      this.loadAll();
    });
  }

  typeLabel(type: string): string {
    return this.ts.translateInstant('notification_channels.type.' + type);
  }

  fieldLabel(def: ConfigSchemaField): string {
    return this.ts.translateInstant(def.label);
  }
}
