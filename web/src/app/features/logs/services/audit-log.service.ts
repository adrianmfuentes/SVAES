import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface AuditLog {
  id: string;
  timestamp: string;
  action: string;
  category: string;
  actor_id: string;
  actor_role: string;
  target_type?: string;
  target_id?: string;
  result: 'success' | 'failure' | 'denied';
  ip_address?: string;
}

export interface AuditLogsResponse {
  total: number;
  logs: AuditLog[];
}

/** Audit log of the platform. */
@Injectable({ providedIn: 'root' })
export class AuditLogService {
  private readonly http = inject(HttpClient);

  list(): Observable<AuditLogsResponse> {
    return this.http.get<AuditLogsResponse>('/api/v1/audit/logs?limit=500');
  }
}
