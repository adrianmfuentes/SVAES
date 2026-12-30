import {
  ApplicationConfig,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
  inject,
  provideAppInitializer,
} from '@angular/core';
import { provideRouter, withPreloading, withInMemoryScrolling } from '@angular/router';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { routes } from './app.routes';
import { SelectivePreloadStrategy } from './core/services/selective-preload.strategy';
import { jwtInterceptor } from './core/interceptors/jwt.interceptor';
import { errorInterceptor } from './core/interceptors/error.interceptor';
import { paginationInterceptor } from './core/interceptors/pagination.interceptor';
import { timeoutInterceptor } from './core/interceptors/timeout.interceptor';
import { TranslationService } from './core/i18n/translation.service';
import { firstValueFrom } from 'rxjs';
import { provideClientHydration } from '@angular/platform-browser';

export function initializeTranslations(): Promise<void> {
  const ts = inject(TranslationService);
  return firstValueFrom(ts.loadTranslationsWithCache(ts.currentLang)).then(() => undefined);
}

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZonelessChangeDetection(),
    provideRouter(routes, withPreloading(SelectivePreloadStrategy), withInMemoryScrolling({ scrollPositionRestoration: 'enabled', anchorScrolling: 'enabled' })),
    provideHttpClient(withInterceptors([paginationInterceptor, jwtInterceptor, errorInterceptor, timeoutInterceptor])),
    provideAppInitializer(initializeTranslations),
    provideClientHydration(),
  ],
};
