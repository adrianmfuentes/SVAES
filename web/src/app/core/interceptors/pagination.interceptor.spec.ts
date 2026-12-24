import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { paginationInterceptor } from './pagination.interceptor';

describe('paginationInterceptor', () => {
  let http: HttpClient;
  let controller: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([paginationInterceptor])), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpClient);
    controller = TestBed.inject(HttpTestingController);
  });

  afterEach(() => controller.verify());

  it('follows rel="next" and returns every item', () => {
    let items: number[] | undefined;
    http.get<number[]>('/api/v1/releases').subscribe((body) => (items = body));

    controller.expectOne('/api/v1/releases').flush([1, 2], {
      headers: { Link: '</api/v1/releases?skip=2&limit=2>; rel="next"' },
    });
    controller.expectOne('/api/v1/releases?skip=2&limit=2').flush([3], {
      headers: { Link: '</api/v1/releases?skip=0&limit=2>; rel="prev"' },
    });

    expect(items).toEqual([1, 2, 3]);
  });

  it('leaves non-list responses untouched', () => {
    let body: unknown;
    http.get('/api/v1/audit/logs').subscribe((value) => (body = value));

    controller.expectOne('/api/v1/audit/logs').flush(
      { total: 900, logs: [] },
      { headers: { Link: '</api/v1/audit/logs?skip=500&limit=500>; rel="next"' } },
    );

    expect(body).toEqual({ total: 900, logs: [] });
  });
});
