import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FeedbackModalComponent } from './feedback-modal.component';
import { FeedbackService, FeedbackPayload } from '../../../core/services/feedback.service';
import { TranslationService } from '../../../core/i18n/translation.service';
import { of, throwError } from 'rxjs';

const FEEDBACK_TRANSLATIONS: Record<string, string> = {
  'feedback.rating_0': 'Sin calificar',
  'feedback.rating_1': 'Muy malo',
  'feedback.rating_2': 'Malo',
  'feedback.rating_3': 'Regular',
  'feedback.rating_4': 'Bueno',
  'feedback.rating_5': 'Excelente',
  'feedback.error': 'No se pudo enviar el feedback. Inténtalo de nuevo.',
};

const tsMock = {
  translateInstant: vi.fn((key: string) => FEEDBACK_TRANSLATIONS[key] ?? key),
  currentLang: 'es',
  lang$: of('es'),
};

describe('FeedbackModalComponent', () => {
  let fixture: ComponentFixture<FeedbackModalComponent>;
  let component: FeedbackModalComponent;
  let mockFeedbackService: {
    submit: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    mockFeedbackService = {
      submit: vi.fn().mockReturnValue(of({ status: 'ok' }))
    };

    await TestBed.configureTestingModule({
      imports: [FeedbackModalComponent],
      providers: [
        { provide: FeedbackService, useValue: mockFeedbackService },
        { provide: TranslationService, useValue: tsMock }
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(FeedbackModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  describe('onSubmit', () => {
    it('should not submit if isValid is false', () => {
      component.payload.name = '';
      component.payload.rating = 0;
      component.payload.comments = '';

      component.onSubmit();

      expect(mockFeedbackService.submit).not.toHaveBeenCalled();
    });

    it('should set submitted true on successful submission', () => {
      component.payload.name = 'Test User';
      component.payload.rating = 5;
      component.payload.comments = 'Great app!';

      component.onSubmit();
      fixture.detectChanges();

      expect(component.submitted).toBeTruthy();
      expect(component.loading).toBeFalsy();
    });

    it('should set error and loading false on failed submission', () => {
      mockFeedbackService.submit.mockReturnValue(throwError(() => new Error('Server error')));
      component.payload.name = 'Test User';
      component.payload.rating = 5;
      component.payload.comments = 'Great app!';

      component.onSubmit();
      fixture.detectChanges();

      expect(component.error).toBe('No se pudo enviar el feedback. Inténtalo de nuevo.');
      expect(component.loading).toBeFalsy();
    });
  });

  describe('star rating interaction', () => {

    it('should handle keyboard navigation across stars', () => {
      const eventRight = new KeyboardEvent('keydown', { key: 'ArrowRight', cancelable: true });
      component.onStarKeydown(eventRight, 2);
      expect(component.payload.rating).toBe(3);

      const eventLeft = new KeyboardEvent('keydown', { key: 'ArrowLeft', cancelable: true });
      component.onStarKeydown(eventLeft, 3);
      expect(component.payload.rating).toBe(2);

      const eventEnd = new KeyboardEvent('keydown', { key: 'End', cancelable: true });
      component.onStarKeydown(eventEnd, 2);
      expect(component.payload.rating).toBe(5);

      const eventHome = new KeyboardEvent('keydown', { key: 'Home', cancelable: true });
      component.onStarKeydown(eventHome, 5);
      expect(component.payload.rating).toBe(1);

      const eventIgnored = new KeyboardEvent('keydown', { key: 'Tab', cancelable: true });
      component.onStarKeydown(eventIgnored, 1);
      expect(component.payload.rating).toBe(1);
    });
  });
});
