import { FocusInvalidDirective } from '../../shared/ui/focus-invalid/focus-invalid.directive';
import { ToastService } from '../../core/services/toast.service';
import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { catchError, of } from 'rxjs';
import { Profile, ProfileRule, ProfileService, SeverityType } from './services/profile.service';
import {
  RULE_CONNECTOR_TYPES_FRONTEND,
  CUSTOM_FIELD_CHECK_OPERATORS,
  ARTIFACT_TYPES,
  ruleSupportsArtifactType,
  defaultArtifactType,
  buildRuleParams,
  ruleToFormValue,
  previewCustomRule,
  CustomPreview,
} from './domain/rule-params';
import { DataTableComponent } from '../../shared/ui/data-table/data-table.component';
import { ModalComponent } from '../../shared/ui/modal/modal.component';

const SCHEDULE_PRESETS: { key: string; cron: string }[] = [
  { key: 'hourly', cron: '0 * * * *' },
  { key: 'daily', cron: '0 6 * * *' },
  { key: 'weekly', cron: '0 6 * * 1' },
];

@Component({
  selector: 'app-profiles',
  standalone: true,
  imports: [FocusInvalidDirective, ModalComponent, DataTableComponent, CommonModule, ReactiveFormsModule, TranslatePipe],
  templateUrl: './profiles.component.html',
  styleUrls: ['./profiles.component.scss'],
})
export class ProfilesComponent implements OnInit {
  private readonly profileService = inject(ProfileService);
  private readonly authService = inject(AuthService);
  private readonly fb = inject(FormBuilder);
  private readonly ts = inject(TranslationService);
  private readonly toast = inject(ToastService);

  private orgId: string | null = null;
  readonly canManage = this.authService.getUserRole() === 'MANAGER';
  readonly isAdmin = false;

  allProfiles = signal<Profile[]>([]);
  templates = signal<Profile[]>([]);
  orgProfiles = signal<Profile[]>([]);
  loading = signal(true);
  error = signal<string | null>(null);

  showModal = signal(false);
  editingProfile = signal<Profile | null>(null);
  saving = signal(false);
  modalError = signal<string | null>(null);
  deletingId = signal<string | null>(null);

  profileRules = signal<ProfileRule[]>([]);
  editingRule = signal<ProfileRule | null>(null);
  showRuleForm = signal(false);
  savingRule = signal(false);
  ruleTemplates = signal<string[]>(['custom_field_check']);
  customOperators = CUSTOM_FIELD_CHECK_OPERATORS;
  customPreviewSample = signal<string>(
    '{\n  "epic_id": "EPIC-1",\n  "status": "APPROVED",\n  "coverage": 85\n}',
  );

  schedulePresets = SCHEDULE_PRESETS;

  profileForm = this.fb.group({
    name: ['', [Validators.required]],
    description: [''],
    schedule: [''],
  });

  ruleForm = this.fb.group({
    rule_template: ['', [Validators.required]],
    severity: ['HIGH' as SeverityType, [Validators.required]],
    artifactType: [''],
    expectedValue: [''],
    approvedStates: [''],
    masterArtifactId: [''],
    masterField: [''],
    customField: [''],
    customOperator: ['non_empty'],
    customValue: [''],
  });

  ngOnInit(): void {
    const user = this.authService.getUser();
    this.orgId = user?.organization_id ?? null;
    if (!this.orgId) {
      this.error.set(this.ts.translateInstant('profiles.loading_error'));
      this.loading.set(false);
      return;
    }
    this.profileService
      .listProfiles(this.orgId)
      .pipe(
        catchError(() => {
          this.error.set(this.ts.translateInstant('profiles.loading_error'));
          return of([]);
        }),
      )
      .subscribe((data) => {
        this.allProfiles.set(data);
        this.templates.set([]);
        this.orgProfiles.set(data);
        this.loading.set(false);
      });
  }

  openCreate(): void {
    this.editingProfile.set(null);
    this.profileRules.set([]);
    this.profileForm.reset({ name: '', description: '', schedule: '' });
    this.modalError.set(null);
    this.showModal.set(true);
  }

  openEdit(p: Profile): void {
    this.editingProfile.set(p);
    this.profileRules.set([]);
    this.profileForm.patchValue({
      name: p.name,
      description: p.description ?? '',
      schedule: p.schedule ?? '',
    });
    this.modalError.set(null);
    this.showModal.set(true);
    this.loadProfileRules(p.id);
  }

  applySchedulePreset(value: string): void {
    if (!value) return;
    this.profileForm.patchValue({ schedule: value === '__clear__' ? '' : value });
  }

  private loadProfileRules(profileId: string): void {
    this.profileService
      .getProfileWithRules(profileId)
      .pipe(catchError(() => of(null)))
      .subscribe((data) => {
        if (data?.rules) {
          this.profileRules.set(data.rules);
        }
      });
  }

  private readonly emptyRuleForm = {
    rule_template: '',
    severity: 'HIGH' as SeverityType,
    artifactType: '',
    expectedValue: '',
    approvedStates: '',
    masterArtifactId: '',
    masterField: '',
    customField: '',
    customOperator: 'non_empty',
    customValue: '',
  };

  openAddRule(): void {
    this.editingRule.set(null);
    this.ruleForm.reset(this.emptyRuleForm);
    this.showRuleForm.set(true);
  }

  openEditRule(rule: ProfileRule): void {
    this.editingRule.set(rule);
    this.ruleForm.patchValue(ruleToFormValue(rule));
    this.showRuleForm.set(true);
  }

  cancelRuleForm(): void {
    this.editingRule.set(null);
    this.ruleForm.reset(this.emptyRuleForm);
    this.showRuleForm.set(false);
  }

  ruleFormControl(name: string): any {
    return this.ruleForm.get(name);
  }

  ruleSupportsArtifactType = ruleSupportsArtifactType;
  artifactTypeOptions = () => ARTIFACT_TYPES;
  defaultArtifactType = defaultArtifactType;
  selectedRuleTemplate = () => this.ruleForm.get('rule_template')?.value ?? '';
  selectedCustomOperator = () => this.ruleForm.get('customOperator')?.value ?? 'non_empty';

  customPreviewResult(): CustomPreview {
    const preview = previewCustomRule(
      this.ruleForm.get('customField')?.value ?? '',
      this.selectedCustomOperator(),
      this.ruleForm.get('customValue')?.value ?? '',
      this.customPreviewSample(),
    );
    return { status: preview.status, message: this.ts.translateInstant(preview.message) };
  }

  artifactTypeLabel(at: string): string {
    return this.ts.translateInstant('artifact_type.' + at) || at;
  }

  ruleArtifactTypeLabel(rule: ProfileRule): string {
    const configured = (rule.params as any)?.['artifact_type'];
    if (configured) {
      return this.artifactTypeLabel(configured as string);
    }
    return '';
  }

  ruleConfiguredArtifactType(rule: ProfileRule): string | null {
    const configured = (rule.params as any)?.['artifact_type'];
    return configured && typeof configured === 'string' ? configured : null;
  }

  formatRuleName(template: string): string {
    const translated = this.ts.translateInstant('rules.' + template);
    if (translated && !translated.startsWith('rules.')) {
      if (/^RV-\d+$/.test(template)) {
        const short =
          translated.length > 25 ? translated.split(' ').slice(0, 3).join(' ') : translated;
        return `${template} - ${short}`;
      }
      return translated;
    }
    return template
      .replaceAll('_', ' ')
      .replace(/has_/i, '')
      .replace(/meets_/i, '')
      .split(' ')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
      .join(' ');
  }

  translateProfileField(value: string | undefined | null): string {
    if (!value) return '—';
    const translated = this.ts.translateInstant(value);
    return translated && !translated.startsWith(value + '.') ? translated : value;
  }

  isEditableProfile(): boolean {
    if (!this.editingProfile()) return true;
    return !this.editingProfile()!.is_default && !this.editingProfile()!.is_system;
  }

  modalTitle(): string {
    if (!this.editingProfile()) return this.ts.translateInstant('profiles.create_title');
    if (this.editingProfile()!.is_default || this.editingProfile()!.is_system)
      return this.ts.translateInstant('profiles.view_title');
    return this.ts.translateInstant('profiles.edit_title');
  }

  isReadonlyProfile(): boolean {
    if (!this.editingProfile()) return false;
    return !!(this.editingProfile()!.is_default || this.editingProfile()!.is_system);
  }

  isViewOnlyProfile(): boolean {
    if (!this.editingProfile()) return false;
    return !!(this.editingProfile()!.is_default || this.editingProfile()!.is_system);
  }

  submitRule(): void {
    if (this.ruleForm.invalid) {
      this.ruleForm.markAllAsTouched();
      this.toast.warning(this.ts.translateInstant('common.field_required'));
      return;
    }
    if (!this.editingProfile()) return;
    this.savingRule.set(true);
    const profileId = this.editingProfile()!.id;
    const editing = this.editingRule();
    const template = this.ruleForm.value.rule_template ?? '';
    const severity = this.ruleForm.value.severity;
    const params = buildRuleParams(template, this.ruleForm.value);

    if (editing) {
      this.profileService
        .updateRule(editing.id, {
          severity,
          params,
        })
        .pipe(
          catchError((err: HttpErrorResponse) => {
            this.modalError.set(
              err.error?.detail ?? this.ts.translateInstant('profiles.rule_saving_error'),
            );
            this.savingRule.set(false);
            return of(null);
          }),
        )
        .subscribe((data) => {
          if (data) {
            this.profileRules.update((rules) =>
              rules.map((r) =>
                r.id === data.id ? { ...r, severity: severity as SeverityType, params } : r,
              ),
            );
            this.cancelRuleForm();
          }
          this.savingRule.set(false);
        });
    } else {
      this.profileService
        .addRule(profileId, {
          rule_template: template,
          severity,
          params,
        })
        .pipe(
          catchError((err: HttpErrorResponse) => {
            this.modalError.set(
              err.error?.detail ?? this.ts.translateInstant('profiles.rule_saving_error'),
            );
            this.savingRule.set(false);
            return of(null);
          }),
        )
        .subscribe((data) => {
          if (data) {
            const newRule: ProfileRule = {
              id: data.id,
              rule_template: data.rule_template,
              severity: severity as SeverityType,
              params,
              display_order: 0,
              is_active: true,
              connector_types: RULE_CONNECTOR_TYPES_FRONTEND[data.rule_template] ?? [],
            };
            this.profileRules.update((rules) => [...rules, newRule]);
            this.cancelRuleForm();
          }
          this.savingRule.set(false);
        });
    }
  }

  deleteRule(rule: ProfileRule): void {
    this.profileService
      .deleteRule(rule.id)
      .pipe(catchError(() => of(null)))
      .subscribe(() => {
        this.profileRules.update((rules) => rules.filter((r) => r.id !== rule.id));
      });
  }

  submitProfile(): void {
    if (this.profileForm.invalid) {
      this.profileForm.markAllAsTouched();
      this.toast.warning(this.ts.translateInstant('common.field_required'));
      return;
    }
    this.saving.set(true);
    this.modalError.set(null);
    const editing = this.editingProfile();
    const name = this.profileForm.value.name ?? '';
    const description = this.profileForm.value.description ?? '';
    const schedule = this.profileForm.value.schedule ?? '';
    const req = editing
      ? this.profileService.updateProfile(editing.id, { name, description, schedule })
      : this.profileService.createProfile(this.orgId!, { name, description, is_default: false });
    req
      .pipe(
        catchError((err: HttpErrorResponse) => {
          this.modalError.set(
            err.error?.detail ?? this.ts.translateInstant('profiles.saving_error'),
          );
          this.saving.set(false);
          return of(null);
        }),
      )
      .subscribe((p) => {
        if (p) {
          const formDesc = this.profileForm.value.description ?? '';
          const rulesCount = this.profileRules().length;
          if (editing) {
            this.orgProfiles.update((list) =>
              list.map((x) =>
                x.id === p.id
                  ? {
                      ...x,
                      name: p.name,
                      description: formDesc,
                      is_default: p.is_default,
                      rules_count: rulesCount,
                      schedule: p.schedule,
                    }
                  : x,
              ),
            );
            this.editingProfile.update((current) =>
              current ? { ...current, schedule: p.schedule } : current,
            );
          } else {
            this.orgProfiles.update((list) => [
              ...list,
              {
                id: p.id,
                name: p.name,
                description: formDesc,
                rules_count: 0,
                is_default: p.is_default,
                is_template: false,
              },
            ]);
          }
          this.showModal.set(false);
        }
        this.saving.set(false);
      });
  }

  deleteProfile(p: Profile): void {
    this.deletingId.set(p.id);
    this.profileService
      .deleteProfile(p.id)
      .pipe(
        catchError(() => {
          this.deletingId.set(null);
          return of(null);
        }),
      )
      .subscribe(() => {
        this.orgProfiles.update((list) => list.filter((x) => x.id !== p.id));
        this.deletingId.set(null);
      });
  }
}
