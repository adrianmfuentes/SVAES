import { TestBed } from '@angular/core/testing';
import { canvasContext, frameQueue, mockIntersectionObserver, mockResizeObserver } from '../../../../../test-support/browser-effects';
import { ParticleMarkComponent, pickPoints } from './particle-mark.component';

describe('ParticleMarkComponent', () => {
  function setup(reduce: boolean, width: number) {
    const frames = frameQueue();
    const observer = mockResizeObserver();
    const intersection = mockIntersectionObserver();
    vi.stubGlobal('matchMedia', () => ({ matches: reduce }));
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
    vi.spyOn(Math, 'random').mockReturnValue(0.1);
    let load!: () => void;
    vi.stubGlobal('Image', class {
      set onload(callback: () => void) { load = callback; }
    });
    const mask = new Uint8ClampedArray(320 * 320 * 4);
    mask[3] = 255;
    mask[7] = 255;
    const ctx = { ...canvasContext(), getImageData: vi.fn(() => ({ data: mask })) };
    const contexts = vi.spyOn(HTMLCanvasElement.prototype, 'getContext')
      .mockReturnValue(ctx as unknown as CanvasRenderingContext2D);
    const fixture = TestBed.createComponent(ParticleMarkComponent);
    const host = fixture.nativeElement as HTMLElement;
    const bounds = vi.spyOn(host, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 0, width, 400));
    fixture.componentRef.setInput('src', '/images/mark.svg');
    fixture.detectChanges();
    return { fixture, host, ctx, contexts, frames, observer, intersection, bounds, load };
  }

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('samples the mark, responds to input and suspends frames when offscreen', () => {
    const { fixture, host, ctx, frames, observer, intersection, bounds, load } = setup(false, 1024);
    load();
    const parent = host.parentElement!;
    expect(ctx.drawImage).toHaveBeenCalledOnce();
    expect(frames.size).toBe(1);
    frames.paint(performance.now());
    const scattered = ctx.fillRect.mock.calls.map((args) => args.slice());
    expect(scattered).toHaveLength(3);
    parent.dispatchEvent(new MouseEvent('pointermove', { clientX: 390, clientY: 55 }));
    parent.dispatchEvent(new MouseEvent('pointerdown', { clientX: 395, clientY: 60 }));
    frames.paint(performance.now() + 1200);
    expect(ctx.fillRect.mock.calls.slice(-3)).not.toEqual(scattered);
    parent.dispatchEvent(new Event('pointerleave'));

    intersection.intersect([{ target: host, isIntersecting: false }]);
    frames.paint(performance.now() + 1300);
    expect(frames.size).toBe(0);
    intersection.intersect([{ target: host, isIntersecting: true }]);
    expect(frames.size).toBe(1);
    document.dispatchEvent(new Event('visibilitychange'));
    expect(frames.size).toBe(1);
    bounds.mockReturnValue(new DOMRect(0, 0, 420, 400));
    observer.resize();
    expect(host.querySelector('canvas')?.width).toBe(420);
    fixture.destroy();
    expect(frames.size).toBe(0);
    expect(observer.disconnect).toHaveBeenCalledOnce();
    expect(intersection.disconnect).toHaveBeenCalledOnce();
  });
});
