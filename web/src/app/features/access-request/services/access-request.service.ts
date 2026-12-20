import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface AccessRequestResponse {
  id: string;
  status: string;
}

/** Public organization access requests. */
@Injectable({ providedIn: 'root' })
export class AccessRequestService {
  private readonly http = inject(HttpClient);

  create(body: unknown): Observable<AccessRequestResponse> {
    return this.http.post<AccessRequestResponse>('/api/v1/access-requests', body);
  }
}
