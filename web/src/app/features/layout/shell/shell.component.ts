import {
  Component,
  ElementRef,
  inject,
  HostListener,
  signal,
  OnInit,
  viewChild,
} from '@angular/core';
import { RouterModule } from '@angular/router';

import { AuthService, MyOrganization } from '../../../core/services/auth.service';
import { TranslationService } from '../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { ConfirmDialogComponent } from '../../../core/components/confirm-dialog/confirm-dialog.component';
import { LangToggleComponent } from '../../../core/components/lang-toggle/lang-toggle.component';
import { ToastComponent } from '../../../core/components/toast/toast.component';

export interface NavItem {
  readonly path: string;
  readonly labelKey: string;
}

export interface NavGroup {
  readonly id: string;
  readonly labelKey: string;
  readonly items: readonly NavItem[];
}

@Component({
  selector: 'app-shell',
  standalone: true,
  imports: [
    RouterModule,
    TranslatePipe,
    LangToggleComponent,
    ToastComponent,
    ConfirmDialogComponent,
  ],
  templateUrl: './shell.component.html',
  styleUrl: './shell.component.scss',
})
export class ShellComponent implements OnInit {
  readonly authService = inject(AuthService);
  private readonly ts = inject(TranslationService);

  sidebarOpen = false;
  confirmLogout = signal(false);
  orgName = signal<string>('');
  myOrganizations = signal<MyOrganization[]>([]);
  orgMenuOpen = signal(false);
  switchingOrg = signal(false);
  switchOrgError = signal<string | null>(null);

  ngOnInit(): void {
    const user = this.authService.getUser();
    const orgId = user?.organization_id;

    this.authService.getMyOrganizations().subscribe({
      next: (orgs) => {
        this.myOrganizations.set(orgs);
        const active = orgs.find((o) => o.is_active);
        if (active) {
          this.orgName.set(active.name);
        } else if (orgId) {
          this.loadOrgNameFallback(orgId);
        }
      },
      error: () => {
        if (orgId) this.loadOrgNameFallback(orgId);
      },
    });
  }

  private loadOrgNameFallback(orgId: string): void {
    this.authService.getOrganization(orgId).subscribe({
      next: (org) => this.orgName.set(org?.name ?? ''),
      error: () => this.orgName.set(''),
    });
  }

  get hasMultipleOrganizations(): boolean {
    return this.myOrganizations().length > 1;
  }

  toggleOrgMenu(): void {
    this.orgMenuOpen.update((open) => !open);
  }

  closeOrgMenu(): void {
    this.orgMenuOpen.set(false);
  }

  switchOrganization(org: MyOrganization): void {
    if (org.is_active || this.switchingOrg()) {
      this.closeOrgMenu();
      return;
    }
    this.switchingOrg.set(true);
    this.switchOrgError.set(null);
    this.authService.switchOrganization(org.organization_id).subscribe({
      next: () => globalThis.location.reload(),
      error: () => {
        this.switchingOrg.set(false);
        this.switchOrgError.set(this.ts.translateInstant('shell.switch_org_error'));
      },
    });
  }

  private readonly hamburger = viewChild<ElementRef<HTMLButtonElement>>('hamburger');

  /** Sidebar entries for the current role, grouped as they are shown. */
  get navGroups(): readonly NavGroup[] {
    if (this.isAdmin) {
      return [
        {
          id: 'system',
          labelKey: 'shell.nav_system',
          items: [{ path: '/app/system', labelKey: 'shell.nav_overview' }],
        },
        {
          id: 'management',
          labelKey: 'shell.nav_management',
          items: [
            { path: '/app/admin', labelKey: 'shell.nav_administration' },
            { path: '/app/logs', labelKey: 'shell.nav_logs' },
          ],
        },
      ];
    }
    const groups: NavGroup[] = [
      {
        id: 'work',
        labelKey: 'shell.nav_work',
        items: [
          { path: '/app/dashboard', labelKey: 'shell.nav_dashboard' },
          { path: '/app/releases', labelKey: 'shell.nav_releases' },
          { path: '/app/projects', labelKey: 'shell.nav_projects' },
        ],
      },
      {
        id: 'verification',
        labelKey: 'shell.nav_verification',
        items: [
          { path: '/app/profiles', labelKey: 'shell.nav_profiles' },
          { path: '/app/connectors', labelKey: 'shell.nav_connectors' },
        ],
      },
    ];
    if (this.isManager) {
      groups.push({
        id: 'organization',
        labelKey: 'shell.nav_organization',
        items: [
          { path: '/app/org-settings', labelKey: 'shell.nav_org_settings' },
          { path: '/app/notification-channels', labelKey: 'shell.nav_notification_channels' },
        ],
      });
    }
    return groups;
  }

  toggleSidebar(): void {
    this.sidebarOpen = !this.sidebarOpen;
  }
  closeSidebar(): void {
    this.sidebarOpen = false;
  }

  /** Escape closes the drawer and returns focus to the button that opened it. */
  @HostListener('window:keydown.escape')
  onEscape(): void {
    const wasOpen = this.sidebarOpen;
    this.sidebarOpen = false;
    this.orgMenuOpen.set(false);
    if (wasOpen) this.hamburger()?.nativeElement.focus();
  }

  @HostListener('document:click', ['$event'])
  onDocumentClick(event: MouseEvent): void {
    if (!this.orgMenuOpen()) return;
    const target = event.target as HTMLElement;
    if (!target.closest('.org-switcher')) {
      this.orgMenuOpen.set(false);
    }
  }

  get isAdmin(): boolean {
    return this.authService.isAdmin();
  }

  get isManager(): boolean {
    return this.authService.getUserRole() === 'MANAGER';
  }

  get isOperator(): boolean {
    return this.authService.getUserRole() === 'OPERATOR';
  }

  get displayName(): string {
    const user = this.authService.getUser();
    return user?.display_name || user?.email || '';
  }

  get roleLabel(): string {
    const role = this.authService.getUserRole();
    const map: Record<string, string> = {
      ADMIN: this.ts.translateInstant('shell.role_admin'),
      MANAGER: this.ts.translateInstant('shell.role_manager'),
      OPERATOR: this.ts.translateInstant('shell.role_operator'),
    };
    return map[role] ?? role;
  }

  logout(): void {
    this.authService.logout();
  }
}
