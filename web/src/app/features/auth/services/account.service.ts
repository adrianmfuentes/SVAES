import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface ActivateResponse {
  access_token: string;
  refresh_token?: string;
  token_type?: string;
}

/** Account recovery and activation (no session required). */
@Injectable({ providedIn: 'root' })
export class AccountService {
  private readonly http = inject(HttpClient);

  forgotPassword(body: unknown): Observable<unknown> {
    return this.http.post<unknown>('/api/v1/auth/forgot-password', body);
  }

  activate(body: unknown): Observable<ActivateResponse> {
    return this.http.post<ActivateResponse>('/api/v1/auth/activate', body);
  }

  resetPassword(body: unknown): Observable<unknown> {
    return this.http.post<unknown>('/api/v1/auth/reset-password', body);
  }
}
