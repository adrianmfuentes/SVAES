import {
  Component,
  ElementRef,
  ViewEncapsulation,
  effect,
  input,
  output,
  viewChild,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';

/**
 * Modal dialog: overlay, panel and header. The body is projected.
 *
 * ```html
 * <app-modal [heading]="'x.title' | t" (closed)="close()">
 *   <p class="modal-body-text">…</p>
 *   <div class="modal-footer">…</div>
 * </app-modal>
 * ```
 * Render it inside an `@if`: it is open while it exists.
 */
@Component({
  selector: 'app-modal',
  imports: [NgTemplateOutlet, TranslatePipe],
  templateUrl: './modal.component.html',
  styleUrls: ['./modal.component.scss'],
  // projected content (footer, body text) belongs to the page, so the dialog styles cannot be scoped
  encapsulation: ViewEncapsulation.None,
})
export class ModalComponent {
  readonly heading = input.required<string>();
  /** `sm` 26rem, `md` 30rem, `lg` 46rem. */
  readonly size = input<'sm' | 'md' | 'lg'>('md');
  /** Uses a native `<dialog>` (top layer, focus trap) instead of a fixed `<div>`. */
  readonly native = input(false);
  /** A yes/no question: the heading alone, without close button. */
  readonly confirm = input(false);
  readonly headingId = input<string | null>(null);
  readonly closed = output<void>();

  private readonly dialog = viewChild<ElementRef<HTMLDialogElement>>('dialog');

  constructor() {
    effect(() => {
      const el = this.dialog()?.nativeElement;
      if (el && !el.open && typeof el.showModal === 'function') el.showModal();
    });
  }

  /** A click on the backdrop closes; clicks inside the panel do not reach here. */
  onBackdrop(event: Event): void {
    if (event.target === event.currentTarget) this.closed.emit();
  }

  onCancel(event: Event): void {
    event.preventDefault();
    this.closed.emit();
  }
}
