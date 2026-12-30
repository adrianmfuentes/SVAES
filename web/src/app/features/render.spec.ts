// Renderiza las pantallas con más plantilla pasando por sus estados principales.
import { signal, Type } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { App } from '../app';
import { appConfig } from '../app.config';
import { FlutedGlassComponent } from '../core/components/fluted-glass/fluted-glass.component';
import { ParticleMarkComponent } from '../core/components/particle-mark/particle-mark.component';
import { RippleFieldComponent } from '../core/components/ripple-field/ripple-field.component';
import { ConnectorsComponent } from './connectors/connectors.component';
import { RecentReleasesTableComponent } from './dashboard/components/recent-releases-table/recent-releases-table.component';
import { AvisoLegalComponent } from './legal/aviso-legal/aviso-legal.component';
import { PrivacidadComponent } from './legal/privacidad/privacidad.component';
import { ProjectsComponent } from './projects/projects.component';
import { AccessRequestFormComponent } from './access-request/access-request-form.component';
import { ActivateAccountComponent } from './auth/activate/activate-account.component';
import { LoginComponent } from './auth/login/login.component';
import { SuccessRateChartComponent } from './dashboard/components/success-rate-chart/success-rate-chart.component';
import { LogsComponent } from './logs/logs.component';
import { OrgSettingsComponent } from './organization/org-settings.component';
import { NotificationPrefsCardComponent } from './profile/components/notification-prefs-card/notification-prefs-card.component';
import { ProfilesComponent } from './profiles/profiles.component';
import { ImportArtifactsDialogComponent } from './releases/release-detail/import-artifacts-dialog/import-artifacts-dialog.component';
import { ReleaseDetailComponent } from './releases/release-detail/release-detail.component';
import { SystemComponent } from './system/system.component';

type State = Record<string, unknown>;

/** Aplica cada estado sobre el componente (señales o campos) y vuelve a pintar. */
function render<T>(component: Type<T>, states: State[], inputs: State = {}): string {
  const fixture = TestBed.createComponent(component);
  for (const [name, value] of Object.entries(inputs)) fixture.componentRef.setInput(name, value);
  fixture.detectChanges();
  const instance = fixture.componentInstance as State;
  let html = '';
  for (const state of states) {
    for (const [key, value] of Object.entries(state)) {
      const current = instance[key] as { set?: (v: unknown) => void } | undefined;
      if (typeof current?.set === 'function') current.set(value);
      else instance[key] = value;
    }
    fixture.componentRef.changeDetectorRef.markForCheck();
    fixture.detectChanges();
    html += (fixture.nativeElement as HTMLElement).innerHTML;
  }
  return html;
}

const at = '2026-01-15T10:00:00Z';

describe('render de pantallas', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
  });

  it('solicitud de acceso', () => {
    const html = render(AccessRequestFormComponent, [
      { currentStep: 1, slugPreview: 'acme' },
      { currentStep: 2, errorMessage: 'fallo' },
      { currentStep: 3, loading: true },
      { submitted: true },
    ]);
    expect(html).toContain('acme');
  });

  it('activación de cuenta', () => {
    const html = render(ActivateAccountComponent, [
      { step: 1 },
      { step: 2, showPassword: signal(true), showConfirm: signal(true), submitError: 'fallo' },
      { loading: true },
      { activationSuccess: true },
      { activationSuccess: false, tokenExpired: true },
    ]);
    expect(html).toContain('fallo');
  });

  it('inicio de sesión', () => {
    const html = render(LoginComponent, [
      { errorKey: 'login.error', loading: true },
      { loading: false, totpRequired: true },
      { totpRequired: false, forgotMode: true },
      { forgotSent: true },
    ]);
    expect(html).toContain('<form');
  });

  it('registro de auditoría', () => {
    const log = {
      id: 'log-12345678', timestamp: at, category: 'auth', result: 'success', action: 'LOGIN',
      actor_id: 'user-12345678', actor_email: 'a@b.c', resource_id: 'res-12345678',
      resource_type: 'release', ip_address: '10.0.0.1', user_id: 'user-12345678',
    };
    const many = Array.from({ length: 30 }, (_, i) => ({ ...log, id: `log-${i}-1234567`, result: ['success', 'failure', 'denied'][i % 3] }));
    const html = render(LogsComponent, [
      { loading: true },
      { loading: false, notAvailable: true },
      { notAvailable: false, allLogs: [], filtered: [] },
      { allLogs: many, filtered: many },
    ]);
    expect(html).toContain('<table');
  });

  it('gráfica de tasa de éxito', () => {
    const data = [1, 3, 20].map((day) => ({
      date: `2026-01-${String(day).padStart(2, '0')}`, total: 4, valid: 2, warnings: 1, invalid: 1, incomplete: 0,
    }));
    const fixture = TestBed.createComponent(SuccessRateChartComponent);
    for (const [name, value] of [['loading', true], ['loading', false], ['error', 'fallo'], ['error', null], ['data', data]] as const) {
      fixture.componentRef.setInput(name, value);
      fixture.detectChanges();
    }
    expect(fixture.nativeElement.querySelectorAll('.legend__item')).toHaveLength(4);
  });

  it('diálogo de importación', () => {
    const connector = { id: 'c1', name: 'Jira', type: 'GESTOR_TAREAS', provider: 'jira', status: 'ACTIVE' };
    const items = [{ ref: 'T-1', title: 'Tarea uno', subtitle: 'abierta' }, { ref: 'T-2', title: 'Tarea dos' }];
    const html = render(
      ImportArtifactsDialogComponent,
      [
        { importConnector: connector, browseLoading: true },
        { browseLoading: false, browseItems: items, showArtifactTypeHelp: true },
        { importExternalRef: 'T-1', browseSearch: 'zzz', importError: 'fallo', importing: true },
        { browseItems: [], browseError: 'sin acceso' },
        { browseManual: true },
      ],
      { releaseId: 'r1', orgId: 'o1', orgConnectors: [connector] },
    );
    expect(html).toContain('Tarea uno');
  });

  it('detalle de release', () => {
    const release = { id: 'r1', name: 'Release uno', version: '1.0.0', status: 'BORRADOR', description: 'desc', created_at: at, updated_at: at, project_id: 'p1', profile_id: 'pf1' };
    const artifact = { id: 'a1', artifact_type: 'TAREA', external_ref: 'T-1', description: 'd', connector_id: 'c1', created_at: at, metadata: {} };
    const rule = { rule_id: 'RV-01', rule_name: 'Regla', result: 'FAILED', severity: 'BLOQUEANTE', message: 'mal', details: 'detalle', evidence: { a: 1 }, elapsed_ms: 1 };
    const result = {
      id: 'v1', release_id: 'r1', verdict: 'NO_VALIDA', status: 'COMPLETED', created_at: at, verified_at: at, duration_ms: 10, elapsed_ms: 10,
      summary: { total: 2, ok: 1, failed: 1 },
      rule_results: [rule, { ...rule, rule_id: 'artifact_fetch_error', result: 'OK', evidence: null }],
    };
    const html = render(ReleaseDetailComponent, [
      { loading: true },
      { loading: false, error: 'fallo' },
      { error: null, release, artifacts: [], latestResult: null, missingConnectorTypes: ['REPO_CODIGO'] },
      { artifacts: [artifact], latestResult: result, verificationHistory: [result, { ...result, id: 'v2', verdict: 'VALIDA' }], expandedRule: 0 },
      { artifactToDelete: 'a1', showVerifyNotice: true, verifying: true, verificationProgress: { stage: 'evaluating', progress: 50, current: 1, total: 2, pct: 50 } },
      { release: { ...release, status: 'EN_VERIFICACION' }, latestResult: { ...result, summary: 'texto' } },
    ]);
    expect(html).toContain('Release uno');
  });

  it('perfiles', () => {
    const profile = { id: 'pf1', name: 'Perfil uno', description: 'd', is_default: false, is_system: false, rules: [], created_at: at, schedule: '0 0 * * *', schedule_enabled: true, schedule_last_run_at: at };
    const rule = { id: 'ru1', rule_template: 'custom_field_check', display_order: 0, severity: 'BLOQUEANTE', is_active: true, connector_types: ['GESTOR_TAREAS'], params: { field: 'status', operator: 'eq', value: 'x', artifact_type: 'TAREA' } };
    const templates = ['custom_field_check', 'RV-06', 'RV-08', 'RV-10'];
    const html = render(ProfilesComponent, [
      { loading: true },
      { loading: false, error: 'fallo' },
      { error: null, templates: [{ ...profile, is_system: true }], orgProfiles: [profile, { ...profile, id: 'pf2', is_default: true, schedule: null }], allProfiles: [profile] },
      { showModal: true, modalError: 'fallo modal' },
      { editingProfile: profile, profileRules: [], ruleTemplates: templates },
      { profileRules: [rule], showRuleForm: true },
      { editingProfile: { ...profile, is_system: true } },
    ]);
    expect(html).toContain('Perfil uno');
  });

  it('estado del sistema', () => {
    const html = render(SystemComponent, [
      { loading: true },
      {
        loading: false, apiVersion: '2.0.0',
        services: [{ key: 'api', name: 'API', status: 'ok', detail: 'bien', latency: 3 }],
        orgs: [{ id: 'o1', name: 'Acme', slug: 'acme', is_active: true, created_at: at }],
        users: [{ id: 'u1', email: 'a@b.c', full_name: 'Ana', role: 'MANAGER', is_active: true, organization_id: 'o1' }],
      },
      { confirmingReload: true },
      { confirmingReload: false, reloadResult: { success: true, rules_loaded: 10, message: 'ok' }, reloadError: 'fallo' },
    ]);
    expect(html).toContain('2.0.0');
  });

  it('ajustes de organización', () => {
    const owner = { id: 'u1', email: 'm@b.c', display_name: 'Marta', role: 'MANAGER', is_active: true, created_at: at };
    const member = { ...owner, id: 'u2', email: 'o@b.c', display_name: 'Omar', role: 'OPERATOR', is_active: false };
    const html = render(OrgSettingsComponent, [
      { membersLoading: true },
      { membersLoading: false, membersError: 'fallo' },
      { membersError: null, members: [owner, member] },
      { showInviteModal: true, inviteError: 'mal', inviteSuccess: 'bien' },
      { memberToRemove: member, removeError: 'mal' },
      { showTransferModal: true, transferError: 'mal', transferSuccess: 'bien' },
    ]);
    expect(html).toContain('Omar');
  });

  it('preferencias de notificación', () => {
    const html = render(NotificationPrefsCardComponent, [
      { notifPrefsLoading: true },
      { notifPrefsLoading: false, notifPrefsError: 'fallo' },
    ]);
    expect(html).toContain('fallo');
  });

  it('proyectos', () => {
    const project = { id: 'p1', name: 'Proyecto uno', description: 'd', is_archived: false, created_at: at };
    const html = render(ProjectsComponent, [
      { loading: true },
      { loading: false, error: 'fallo' },
      { error: null, projects: [project, { ...project, id: 'p2', is_archived: true }] },
      { projectToArchive: project },
      { editingProject: project, editProfiles: [{ id: 'pf1', name: 'Perfil' }], editError: 'mal' },
    ]);
    expect(html).toContain('Proyecto uno');
  });

  it('tabla de releases recientes', () => {
    const release = { id: 'r1', name: 'Release uno', version: '1.0.0', status: 'VERIFICADO', verdict: 'VALIDA', project_name: 'P', created_at: at, updated_at: at };
    const fixture = TestBed.createComponent(RecentReleasesTableComponent);
    const releases = [release, { ...release, id: 'r2', verdict: 'NO_VALIDA' }, { ...release, id: 'r3', verdict: null }];
    for (const [name, value] of [['loading', true], ['loading', false], ['error', 'fallo'], ['error', null], ['releases', releases]] as const) {
      fixture.componentRef.setInput(name, value);
      fixture.detectChanges();
    }
    expect(fixture.nativeElement.textContent).toContain('Release uno');
  });

  it('conectores', () => {
    const connector = { id: 'c1', name: 'Repo uno', type: 'REPO_CODIGO', implementation: 'GITHUB', status: 'ACTIVE', created_at: at, webhook_enabled: true };
    const html = render(ConnectorsComponent, [
      { loading: true },
      { loading: false, error: 'fallo' },
      { error: null, connectors: [connector], orgConnectors: [connector], globalConnectors: [connector] },
      { showModal: true, modalError: 'mal' },
      { showWebhookModal: true, webhookConnector: connector, webhookSecret: 's3cr3t', webhookError: 'mal' },
    ]);
    expect(html).toContain('Repo uno');
  });

  it('pantallas estáticas y decorativas', () => {
    expect(appConfig.providers.length).toBeGreaterThan(0);
    for (const component of [App, AvisoLegalComponent, PrivacidadComponent, ParticleMarkComponent, RippleFieldComponent]) {
      const fixture = TestBed.createComponent(component as Type<unknown>);
      fixture.detectChanges();
      expect(fixture.nativeElement).toBeTruthy();
      fixture.destroy();
    }
    const glass = TestBed.createComponent(FlutedGlassComponent);
    glass.componentRef.setInput('scenes', [{ selector: '.sin-seccion', ground: '#000' }]);
    glass.detectChanges();
    glass.destroy();
  });
});
