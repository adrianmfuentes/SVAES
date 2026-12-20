import { Component, HostListener, OnInit, inject, signal } from '@angular/core';
import { RouterModule } from '@angular/router';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { LangToggleComponent } from '../../core/components/lang-toggle/lang-toggle.component';
import { SiteFooterComponent } from '../../core/components/site-footer/site-footer.component';
import { SeoService } from '../../core/services/seo.service';

/** Sections reachable from the navbar, footer and in-page links. */
export type SectionId = 'que-hace' | 'investigacion';

@Component({
  selector: 'app-landing',
  standalone: true,
  imports: [RouterModule, TranslatePipe, LangToggleComponent, SiteFooterComponent],
  templateUrl: './landing.component.html',
  styleUrl: './landing.component.scss',
})
export class LandingComponent implements OnInit {
  private readonly seo = inject(SeoService);

  readonly menuOpen = signal(false);

  readonly sections: readonly { readonly id: SectionId; readonly labelKey: string }[] = [
    { id: 'investigacion', labelKey: 'landing.nav_research' },
    { id: 'que-hace', labelKey: 'landing.nav_product' },
  ];

  /** The four things SVAES does with a release, in order. */
  readonly stations = ['link', 'read', 'eval', 'decide'] as const;

  readonly researchSteps = ['requirement', 'evidence', 'compare', 'result'] as const;

  ngOnInit(): void {
    this.seo.setPage({
      title: 'SVAES | Verificación Automática de Entregas',
      fullTitle: true,
      description:
        'Antes de publicar una versión, SVAES comprueba que sus tareas, código y documentos existen, están completos y encajan entre sí, y guarda el motivo de cada decisión.',
      path: '/',
    });

    this.seo.setJsonLd({
      '@context': 'https://schema.org',
      '@type': 'SoftwareApplication',
      name: 'SVAES',
      alternateName: 'Sistema de Verificación Automática de Entregas',
      applicationCategory: 'BusinessApplication',
      operatingSystem: 'Web',
      url: 'https://svaes.adrianmf.dev/',
      description:
        'Sistema de verificación automática de entregas: conecte sus herramientas de desarrollo, defina reglas de verificación y obtenga trazabilidad completa de cada release.',
    });
  }

  /** The logo on the home page scrolls to the top instead of reloading. */
  goTop(event: Event): void {
    event.preventDefault();
    this.menuOpen.set(false);
    window.scrollTo({ top: 0, behavior: this.scrollBehavior() });
    document.getElementById('main-content')?.focus({ preventScroll: true });
    history.replaceState(null, '', '/');
  }

  toggleMenu(): void {
    this.menuOpen.update((open) => !open);
  }

  @HostListener('document:keydown.escape')
  closeMenu(): void {
    this.menuOpen.set(false);
  }

  /**
   * Scrolls to a section and moves keyboard focus to its heading, so screen-reader
   * and keyboard users land where the visual jump takes them (WCAG 2.4.3).
   */
  goTo(id: string, event: Event): void {
    event.preventDefault();
    this.menuOpen.set(false);

    const target = document.getElementById(id);
    if (!target) return;

    target.scrollIntoView({ behavior: this.scrollBehavior(), block: 'start' });
    target.focus({ preventScroll: true });
    history.replaceState(null, '', `#${id}`);
  }

  private scrollBehavior(): ScrollBehavior {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
    return reduce ? 'auto' : 'smooth';
  }
}
