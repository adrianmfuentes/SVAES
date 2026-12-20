import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { firstValueFrom } from 'rxjs';
import { TranslationService } from './translation.service';

describe('TranslationService', () => {
  let service: TranslationService;
  let controller: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();

    TestBed.configureTestingModule({
      providers: [
        TranslationService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    service = TestBed.inject(TranslationService);
    controller = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    controller.verify();
    localStorage.clear();
  });

  describe('loadTranslationsWithCache', () => {
    it('should return cached translations when available', async () => {
      const cached = { hello: 'Hello cached', world: 'World cached' };
      localStorage.setItem('svaes-i18n-v2-en', JSON.stringify(cached));

      const promise = firstValueFrom(service.loadTranslationsWithCache('en'));

      const result = await promise;
      expect(result).toEqual(cached);
      expect(service.translateInstant('hello')).toBe('Hello cached');

      const bgReq = controller.expectOne('/assets/i18n/en.json');
      bgReq.flush({ hello: 'Updated' });
    });

    it('should fetch and cache when no cache exists', async () => {
      const data = { hello: 'Hola' };

      const promise = firstValueFrom(service.loadTranslationsWithCache('es'));

      const req = controller.expectOne('/assets/i18n/es.json');
      req.flush(data);

      const result = await promise;
      expect(result).toEqual(data);
      expect(localStorage.getItem('svaes-i18n-v2-es')).toBe(JSON.stringify(data));
    });
  });

  describe('translate', () => {
    it('should return an observable that emits translation on language change', async () => {
      const data = { hello: 'Hola', hello_en: 'Hello' };
      const p = firstValueFrom(service.loadTranslations('es'));
      const r = controller.expectOne('/assets/i18n/es.json');
      r.flush(data);
      await p;

      const values: string[] = [];
      service.translate('hello').subscribe((v) => values.push(v));

      service.setLanguage('en');

      expect(values).toEqual(['Hola', 'Hola']);
    });
  });
});
