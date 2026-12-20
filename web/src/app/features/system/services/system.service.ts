import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface Org {
  id: string;
  name: string;
  slug: string;
}

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  role: string;
  is_active: boolean;
}

export interface RulesReloadResult {
  success: boolean;
  rules_loaded: number;
  message: string;
}

/** Platform status and maintenance (ADMIN). */
@Injectable({ providedIn: 'root' })
export class SystemService {
  private readonly http = inject(HttpClient);

  health(): Observable<HealthResponse> {
    return this.http.get<HealthResponse>('/health');
  }

  organizations(): Observable<Org[]> {
    return this.http.get<Org[]>('/api/v1/organizations');
  }

  users(): Observable<AdminUser[]> {
    return this.http.get<AdminUser[]>('/api/v1/admin/users?limit=200');
  }

  connectorTypes(): Observable<unknown[]> {
    return this.http.get<unknown[]>('/api/v1/connectors/types');
  }

  reloadRules(): Observable<RulesReloadResult> {
    return this.http.post<RulesReloadResult>('/api/v1/admin/rules/reload', {});
  }
}
