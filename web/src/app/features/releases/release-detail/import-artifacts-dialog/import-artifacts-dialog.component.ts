import { ToastService } from '../../../../core/services/toast.service';
import {
  Component,
  ElementRef,
  OnDestroy,
  computed,
 
  inject,
  input,
  output,
  signal,
 
} from '@angular/core';
import { catchError, debounceTime, distinctUntilChanged, of, Subject, Subscription } from 'rxjs';
import { TranslationService } from '../../../../core/i18n/translation.service';
import { TranslatePipe } from '../../../../core/i18n/translate.pipe';
import { ConnectorApiItem } from '../../../connectors/services/connector.service';
import { BrowseItem, ReleaseService } from '../../services/release.service';
import { ModalComponent } from '../../../../shared/ui/modal/modal.component';

const CONNECTOR_TYPE_TO_ARTIFACT: Record<string, string[]> = {
  GESTOR_TAREAS: ['TAREA', 'CAMBIO'],
  REPO_CODIGO: ['CODIGO'],
  SISTEMA_DOCUMENTAL: ['DOCUMENTO'],
  HERRAMIENTA_PLANIFICACION: ['PLAN'],
  GESTION_CAMBIOS: ['CAMBIO', 'TAREA'],
};

/** Dialog to attach an artifact from one of the organisation's connectors to a release. */
@Component({
  selector: 'app-import-artifacts-dialog',
  imports: [ModalComponent, TranslatePipe],
  templateUrl: './import-artifacts-dialog.component.html',
  styleUrls: ['./import-artifacts-dialog.component.scss'],
})
export class ImportArtifactsDialogComponent implements OnDestroy {
  private readonly releaseService = inject(ReleaseService);
  private readonly ts = inject(TranslationService);
  private readonly toast = inject(ToastService);

  readonly releaseId = input.required<string>();
  readonly orgId = input.required<string>();
  readonly orgConnectors = input<ConnectorApiItem[]>([]);
  readonly connectorsLoading = input(false);
  readonly reloadArtifacts = input<() => void>(() => undefined);
  readonly closed = output<void>();

  importConnector = signal<ConnectorApiItem | null>(null);
  importArtifactType = signal<string>('TAREA');
  importExternalRef = signal('');
  importDescription = signal('');
  importing = signal(false);
  importError = signal<string | null>(null);
  showArtifactTypeHelp = signal(false);

  browseItems = signal<BrowseItem[]>([]);
  browseLoading = signal(false);
  browseError = signal<string | null>(null);
  browseSearch = signal('');
  browseManual = signal(false);

  filteredBrowseItems = computed(() => {
    const q = this.browseSearch().toLowerCase().trim();
    if (!q) return this.browseItems();
    return this.browseItems().filter(
      (i) => i.title.toLowerCase().includes(q) || i.ref.toLowerCase().includes(q),
    );
  });

  availableArtifactTypes = computed(() => {
    const conn = this.importConnector();
    if (!conn) return ['TAREA', 'CODIGO', 'DOCUMENTO', 'PLAN', 'CAMBIO'];
    return CONNECTOR_TYPE_TO_ARTIFACT[conn.connector_type] ?? ['TAREA'];
  });

  private readonly browseSearchSubject = new Subject<string>();
  private browseSearchSub?: Subscription;
  private activeBrowseConn: ConnectorApiItem | null = null;
  ngOnDestroy(): void {
    this.browseSearchSub?.unsubscribe();
  }

  closeImportModal(): void {
    this.closed.emit();
  }

  onConnectorSelect(connectorId: string): void {
    const conn = this.orgConnectors().find((c) => c.id === connectorId);
    this.importConnector.set(conn || null);
    this.importExternalRef.set('');
    this.importDescription.set('');
    this.browseItems.set([]);
    this.browseError.set(null);
    this.browseSearch.set('');
    this.browseManual.set(false);

    if (!conn) return;

    this.activeBrowseConn = conn;
    const artifactTypes = CONNECTOR_TYPE_TO_ARTIFACT[conn.connector_type] ?? ['TAREA'];
    this.importArtifactType.set(artifactTypes[0]);

    // Cargar sin filtro de texto: cada conector expone un listado por defecto
    // (issues abiertas, páginas recientes, tareas de la lista configurada...).
    // Precargar con el nombre de la entrega restringía la búsqueda a coincidencias
    // literales de texto, que casi nunca existen fuera de Confluence.
    this.fetchBrowseItems(conn, '');

    this.browseSearchSub?.unsubscribe();
    this.browseSearchSub = this.browseSearchSubject
      .pipe(debounceTime(400), distinctUntilChanged())
      .subscribe((q) => {
        if (this.activeBrowseConn) this.fetchBrowseItems(this.activeBrowseConn, q);
      });
  }

  onBrowseSearchInput(value: string): void {
    this.browseSearch.set(value);
    this.browseSearchSubject.next(value);
  }

  private fetchBrowseItems(conn: ConnectorApiItem, q: string): void {
    this.browseLoading.set(true);
    this.browseError.set(null);
    this.releaseService
      .browseConnector(this.orgId(), conn.id, q)
      .pipe(
        catchError(() => {
          this.browseError.set(this.ts.translateInstant('release.browse_error'));
          this.browseLoading.set(false);
          return of([] as BrowseItem[]);
        }),
      )
      .subscribe((items) => {
        this.browseItems.set(items);
        this.browseLoading.set(false);
      });
  }

  selectBrowseItem(item: BrowseItem): void {
    this.importExternalRef.set(item.ref);
    this.importDescription.set(item.title);
  }

  clearBrowseSelection(): void {
    this.importExternalRef.set('');
    this.importDescription.set('');
  }

  importArtifacts(): void {
    if (!this.importConnector() || !this.importExternalRef()) { this.toast.warning(this.ts.translateInstant('common.disabled_tooltip.no_connector')); return; }
    const connector = this.importConnector();
    if (!connector || !this.importExternalRef()) {
      this.importError.set(this.ts.translateInstant('release.select_connector_error'));
      return;
    }
    this.importing.set(true);
    this.importError.set(null);

    const body = {
      artifacts: [
        {
          connector_instance_id: connector.id,
          connector_implementation: connector.connector_implementation,
          artifact_type: this.importArtifactType(),
          external_ref: this.importExternalRef(),
          description: this.importDescription(),
        },
      ],
    };

    this.releaseService
      .importArtifacts(this.releaseId(), body)
      .pipe(
        catchError((err) => {
          this.importError.set(
            err.error?.detail || this.ts.translateInstant('release.import_error'),
          );
          this.importing.set(false);
          return of(null);
        }),
      )
      .subscribe((result) => {
        this.importing.set(false);
        if (result) {
          this.closeImportModal();
          this.reloadArtifacts()();
        }
      });
  }
}
