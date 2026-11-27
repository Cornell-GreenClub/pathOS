'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Download,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';

const POSTER_IMAGE_SRC = '/images/pathos-poster-spring-2026.png';
const POSTER_PDF_SRC = '/pathos-poster-spring-2026.pdf';
const POSTER_PDF_FILENAME = 'pathos-poster-spring-2026.pdf';

const MIN_ZOOM = 1;
const MAX_ZOOM = 3.5;
const ZOOM_STEP = 0.5;

export default function PosterShowcase() {
  const [isOpen, setIsOpen] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [isDragging, setIsDragging] = useState(false);

  const viewportRef = useRef<HTMLDivElement>(null);
  const pendingFocusRef = useRef<{ relX: number; relY: number } | null>(null);
  const dragStateRef = useRef({
    active: false,
    moved: false,
    startX: 0,
    startY: 0,
    scrollLeft: 0,
    scrollTop: 0,
  });

  const openModal = useCallback(() => {
    setZoom(1);
    pendingFocusRef.current = null;
    setIsOpen(true);
  }, []);

  const closeModal = useCallback(() => {
    setIsOpen(false);
    setZoom(1);
    setIsDragging(false);
    pendingFocusRef.current = null;
  }, []);

  const handleZoomIn = useCallback(() => {
    setZoom((prev) => Math.min(MAX_ZOOM, Number((prev + ZOOM_STEP).toFixed(2))));
  }, []);

  const handleZoomOut = useCallback(() => {
    setZoom((prev) => Math.max(MIN_ZOOM, Number((prev - ZOOM_STEP).toFixed(2))));
  }, []);

  const handleResetZoom = useCallback(() => {
    setZoom(1);
    pendingFocusRef.current = null;
    if (viewportRef.current) {
      viewportRef.current.scrollTo({ top: 0, left: 0, behavior: 'smooth' });
    }
  }, []);

  useEffect(() => {
    if (!isOpen) return;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        closeModal();
      } else if (event.key === '+' || event.key === '=') {
        handleZoomIn();
      } else if (event.key === '-') {
        handleZoomOut();
      } else if (event.key === '0') {
        handleResetZoom();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, closeModal, handleZoomIn, handleZoomOut, handleResetZoom]);

  // Center the viewport on the clicked spot after zooming in from 100% -> 200%.
  useEffect(() => {
    if (!isOpen || zoom <= 1 || !pendingFocusRef.current || !viewportRef.current) {
      return;
    }
    const { relX, relY } = pendingFocusRef.current;
    pendingFocusRef.current = null;

    requestAnimationFrame(() => {
      const el = viewportRef.current;
      if (!el) return;
      const targetX = relX * el.scrollWidth - el.clientWidth / 2;
      const targetY = relY * el.scrollHeight - el.clientHeight / 2;
      el.scrollTo({
        left: Math.max(0, targetX),
        top: Math.max(0, targetY),
      });
    });
  }, [isOpen, zoom]);

  const handleMouseDown = (event: React.MouseEvent<HTMLDivElement>) => {
    if (zoom <= 1 || !viewportRef.current) return;
    dragStateRef.current = {
      active: true,
      moved: false,
      startX: event.clientX,
      startY: event.clientY,
      scrollLeft: viewportRef.current.scrollLeft,
      scrollTop: viewportRef.current.scrollTop,
    };
    setIsDragging(true);
  };

  const handleMouseMove = (event: React.MouseEvent<HTMLDivElement>) => {
    if (!dragStateRef.current.active || !viewportRef.current) return;
    const dx = event.clientX - dragStateRef.current.startX;
    const dy = event.clientY - dragStateRef.current.startY;
    if (Math.abs(dx) > 4 || Math.abs(dy) > 4) {
      dragStateRef.current.moved = true;
    }
    viewportRef.current.scrollLeft = dragStateRef.current.scrollLeft - dx;
    viewportRef.current.scrollTop = dragStateRef.current.scrollTop - dy;
  };

  const handleMouseUpOrLeave = () => {
    if (!dragStateRef.current.active) return;
    dragStateRef.current.active = false;
    setIsDragging(false);
  };

  const handleViewportClick = (event: React.MouseEvent<HTMLDivElement>) => {
    if (dragStateRef.current.moved) {
      dragStateRef.current.moved = false;
      return;
    }
    if (event.target === event.currentTarget) {
      closeModal();
    }
  };

  const handleImageClick = (event: React.MouseEvent<HTMLImageElement>) => {
    event.stopPropagation();
    if (dragStateRef.current.moved) {
      dragStateRef.current.moved = false;
      return;
    }
    if (zoom === 1) {
      const rect = event.currentTarget.getBoundingClientRect();
      pendingFocusRef.current = {
        relX: (event.clientX - rect.left) / rect.width,
        relY: (event.clientY - rect.top) / rect.height,
      };
      setZoom(2);
    } else {
      pendingFocusRef.current = null;
      setZoom(1);
    }
  };

  return (
    <>
      <section className="py-16 md:py-24 px-6 md:px-[49px] bg-gradient-to-br from-green-50 via-white to-green-50">
        <div className="max-w-6xl mx-auto">
          <div className="mb-10 max-w-2xl">
            <h2 className="poppins-bold text-4xl md:text-5xl text-gray-900 leading-tight">
              Research <span className="pathos-green">Poster</span>
            </h2>
            <p className="poppins-regular text-lg text-gray-700 mt-3">
              Explore our Spring 2026 poster covering our physics-based fuel
              model, simulated annealing optimizer, AWS Wake-on-Demand
              architecture, and stakeholder outreach.
            </p>
          </div>

          <div className="rounded-2xl overflow-hidden bg-white border border-gray-200 shadow-xl transition-shadow duration-300 hover:shadow-2xl">
            <div
              role="button"
              tabIndex={0}
              onClick={openModal}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault();
                  openModal();
                }
              }}
              aria-label="Open high-resolution Spring 2026 research poster viewer"
              className="group relative cursor-zoom-in focus:outline-none focus:ring-4 focus:ring-inset focus:ring-[#034626]/30"
            >
              <img
                src={POSTER_IMAGE_SRC}
                alt="pathOS: Smarter Routes for a Greener Future — Spring 2026 Research Poster"
                loading="lazy"
                className="w-full h-auto block"
              />
              <div className="absolute inset-0 bg-black/0 group-hover:bg-black/15 transition-colors duration-300 flex items-center justify-center pointer-events-none">
                <span className="opacity-0 group-hover:opacity-100 transition-opacity duration-200 inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-white/95 text-[#034626] poppins-semibold text-sm shadow-lg border border-gray-200">
                  <ZoomIn className="w-4 h-4" />
                  <span>Click to zoom</span>
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {isOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Spring 2026 Research Poster Viewer"
          className="fixed inset-0 z-50 flex flex-col bg-black/90 backdrop-blur-sm"
        >
          {/* Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 md:px-6 py-3 bg-gray-950/95 border-b border-white/10 text-white">
            <div className="min-w-0">
              <p className="poppins-semibold text-sm md:text-base truncate">
                pathOS: Smarter Routes for a Greener Future
              </p>
              <p className="text-xs text-gray-400 truncate">
                {zoom === 1
                  ? 'Click anywhere on the poster to zoom in'
                  : 'Drag to pan · Click poster to fit'}
              </p>
            </div>

            <div className="flex items-center gap-1.5 sm:gap-2">
              <button
                type="button"
                onClick={handleZoomOut}
                disabled={zoom <= MIN_ZOOM}
                aria-label="Zoom out"
                className="p-2 rounded-lg bg-white/10 hover:bg-white/20 disabled:opacity-40 disabled:pointer-events-none transition-colors"
              >
                <ZoomOut className="w-4 h-4" />
              </button>
              <span className="min-w-[3.5rem] text-center text-xs sm:text-sm poppins-medium tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={handleZoomIn}
                disabled={zoom >= MAX_ZOOM}
                aria-label="Zoom in"
                className="p-2 rounded-lg bg-white/10 hover:bg-white/20 disabled:opacity-40 disabled:pointer-events-none transition-colors"
              >
                <ZoomIn className="w-4 h-4" />
              </button>

              <div className="w-px h-5 bg-white/15 mx-1" />

              <a
                href={POSTER_PDF_SRC}
                download={POSTER_PDF_FILENAME}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-[#034626] hover:bg-[#046b3a] text-white text-xs sm:text-sm poppins-semibold transition-colors"
              >
                <Download className="w-4 h-4" />
                <span className="hidden sm:inline">PDF</span>
              </a>
              <button
                type="button"
                onClick={closeModal}
                aria-label="Close poster viewer"
                className="p-2 rounded-lg bg-white/10 hover:bg-white/20 text-white transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Scrollable / Pannable Viewport */}
          <div
            ref={viewportRef}
            onClick={handleViewportClick}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUpOrLeave}
            onMouseLeave={handleMouseUpOrLeave}
            className={`flex-1 overflow-auto flex p-3 sm:p-6 select-none ${
              zoom > 1
                ? isDragging
                  ? 'cursor-grabbing'
                  : 'cursor-grab'
                : 'cursor-default'
            }`}
          >
            <div className="m-auto flex-shrink-0">
              <img
                src={POSTER_IMAGE_SRC}
                alt="pathOS: Smarter Routes for a Greener Future — Spring 2026 Research Poster"
                draggable={false}
                onClick={handleImageClick}
                style={
                  zoom === 1
                    ? undefined
                    : {
                        width: `max(${zoom * 75}vw, ${zoom * 800}px)`,
                      }
                }
                className={
                  zoom === 1
                    ? 'max-h-[calc(100vh-7.5rem)] max-w-[94vw] w-auto h-auto rounded-lg shadow-2xl cursor-zoom-in'
                    : 'max-w-none h-auto rounded-lg shadow-2xl cursor-zoom-out'
                }
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
