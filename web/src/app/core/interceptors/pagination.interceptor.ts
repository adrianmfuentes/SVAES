import { HttpInterceptorFn, HttpParams, HttpResponse } from '@angular/common/http';
import { expand, filter, last, of, reduce, switchMap, EMPTY } from 'rxjs';

const NEXT_LINK = /<([^<>]+)>;\s*rel="next"/;

function nextUrl(response: HttpResponse<unknown>): string | undefined {
  return Array.isArray(response.body) ? NEXT_LINK.exec(response.headers.get('Link') ?? '')?.[1] : undefined;
}

/** Las listas de la API llegan paginadas: sigue `Link: rel="next"` y entrega la lista completa. */
export const paginationInterceptor: HttpInterceptorFn = (req, next) => {
  if (req.method !== 'GET') {
    return next(req);
  }

  return next(req).pipe(
    switchMap((event) => {
      if (!(event instanceof HttpResponse) || !nextUrl(event)) {
        return of(event);
      }
      const page = (url: string) =>
        next(req.clone({ url, params: new HttpParams() })).pipe(
          filter((e): e is HttpResponse<unknown> => e instanceof HttpResponse),
          last(),
        );
      return of(event).pipe(
        expand((response) => {
          const url = nextUrl(response);
          return url ? page(url) : EMPTY;
        }),
        reduce((all: HttpResponse<unknown>, response: HttpResponse<unknown>) => response.clone({ body: [...(all.body as unknown[]), ...(response.body as unknown[])] }),
          event.clone({ body: [] as unknown[] }) as HttpResponse<unknown>),
      );
    }),
  );
};
