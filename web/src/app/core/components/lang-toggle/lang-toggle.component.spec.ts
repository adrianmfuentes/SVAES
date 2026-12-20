import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { LangToggleComponent } from './lang-toggle.component';
import { TranslationService } from '../../i18n/translation.service';

describe('LangToggleComponent', () => {
  let component: LangToggleComponent;
  let fixture: ComponentFixture<LangToggleComponent>;
  let tsMock: {
    currentLang: string;
    setLanguage: ReturnType<typeof vi.fn>;
    loadTranslationsWithCache: ReturnType<typeof vi.fn>;
    lang$: ReturnType<typeof vi.fn>;
    translateInstant: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    TestBed.resetTestingModule();
    tsMock = {
      currentLang: 'es',
      setLanguage: vi.fn(),
      loadTranslationsWithCache: vi.fn().mockReturnValue(of({})),
      lang$: vi.fn(),
      translateInstant: vi.fn().mockImplementation((key: string) => key),
    };

    await TestBed.configureTestingModule({
      imports: [LangToggleComponent],
      providers: [
        { provide: TranslationService, useValue: tsMock },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(LangToggleComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  it('TC-UNI-FE-COM-01: should create the component', () => {
    console.log('TC-UNI-FE-COM-01 PASS');
    expect(component).toBeTruthy();
  });

  it('should call setLang switching to other language', () => {
    // El componente aplica el idioma tras una animación salvo con prefers-reduced-motion.
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    component.setLang('en');

    expect(tsMock.loadTranslationsWithCache).toHaveBeenCalledWith('en');
    expect(tsMock.setLanguage).toHaveBeenCalledWith('en');
  });
});
