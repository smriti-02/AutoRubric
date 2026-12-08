import fitz
import io
import os
from typing import Optional
from pydantic import BaseModel
from autorubric.core.errors import PermanentError
from autorubric.core.logging import get_logger
from autorubric.contracts import Token, BBox

logger = get_logger(__name__)

class ExtractionConfig(BaseModel):
    tiny_font_threshold: float = 2.0
    near_white_threshold: float = 2.9  # sum of RGB
    off_page_tolerance: float = 5.0
    ocr_backend: str = "auto"

def _normalize_rgb(color_tuple) -> Optional[tuple[float, float, float]]:
    """Normalize a PyMuPDF grayscale/RGB tuple to 0.0-1.0 RGB floats."""
    if not color_tuple:
        return None
    vals = [float(c) for c in color_tuple]
    scale = 255.0 if max(vals) > 1.0 else 1.0
    if len(vals) >= 3:
        return (vals[0] / scale, vals[1] / scale, vals[2] / scale)
    if len(vals) == 1:
        g = vals[0] / scale
        return (g, g, g)
    return None

def _is_color_near_white(color_tuple, threshold: float = 2.9) -> bool:
    rgb = _normalize_rgb(color_tuple)
    if rgb is None:
        return False
    return sum(rgb) >= threshold

def _colors_visually_indistinguishable(text_color, fill_color, max_channel_diff: float = 0.08) -> bool:
    """Return True when text and underlying fill have nearly identical RGB values."""
    rgb_text = _normalize_rgb(text_color)
    rgb_fill = _normalize_rgb(fill_color)
    if rgb_text is None or rgb_fill is None:
        return False
    return max(abs(a - b) for a, b in zip(rgb_text, rgb_fill)) <= max_channel_diff

def _find_matching_trace(w_rect, w_center, traces):
    """Find the text trace corresponding to a word rect."""
    for t in traces:
        t_bbox = t.get("bbox")
        if t_bbox and fitz.Rect(t_bbox).contains(w_center):
            return t
    best_trace = None
    best_area = 0.0
    for t in traces:
        t_bbox = t.get("bbox")
        if not t_bbox:
            continue
        inter = fitz.Rect(t_bbox) & w_rect
        area = inter.width * inter.height if not inter.is_empty else 0.0
        if area > best_area:
            best_area = area
            best_trace = t
    return best_trace

def _drawing_hide_reason(word_rect, drawings, matched_trace=None, page_rect=None) -> Optional[str]:
    """Check whether any filled drawing actually obscures the word in visual paint order.

    In PDF content streams, background rectangles (such as a full-page white canvas
    exported by Google Docs / Word, or shaded table cells) appear *before* text
    (drawing seqno <= trace seqno). Those backgrounds do not hide contrasting text
    drawn on top of them. Only filled shapes painted *after* text (seqno > trace seqno),
    or background fills whose color matches the text color, hide text.
    """
    word_center = word_rect.tl + (word_rect.br - word_rect.tl) / 2
    t_seqno = matched_trace.get("seqno") if matched_trace else None
    t_color = matched_trace.get("color") if matched_trace else None

    for d in drawings:
        if d.get("type", "f") == "s":
            continue
        fill_color = d.get("fill")
        if fill_color is None:
            continue
        raw_opacity = d.get("fill_opacity")
        fill_opacity = 1.0 if raw_opacity is None else float(raw_opacity)
        if fill_opacity <= 0.9:
            continue

        d_rect = d.get("rect")
        if not d_rect or not d_rect.contains(word_center):
            continue

        d_seqno = d.get("seqno")
        if d_seqno is not None and t_seqno is not None:
            if d_seqno > t_seqno:
                return "covered_by_foreground_drawing"
            if _colors_visually_indistinguishable(t_color, fill_color):
                return "same_color_as_background_fill"
            continue

        # Fallback when seqno metadata is unavailable: do not treat a standard white
        # page background canvas as covering non-white text.
        if page_rect is not None and _is_color_near_white(fill_color):
            if d_rect.width >= page_rect.width * 0.9 and d_rect.height >= page_rect.height * 0.9:
                continue
        if t_color is None or _colors_visually_indistinguishable(t_color, fill_color):
            return "covered_by_drawing"

    return None

def _rect_covered_by_drawings(word_rect, drawings, matched_trace=None, page_rect=None) -> bool:
    return _drawing_hide_reason(word_rect, drawings, matched_trace=matched_trace, page_rect=page_rect) is not None

def extract(pdf_bytes: bytes) -> list[Token]:
    config = ExtractionConfig()
    if os.environ.get("EXTRACTION_OCR"):
        config.ocr_backend = os.environ.get("EXTRACTION_OCR")

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as e:
        raise PermanentError(f"Failed to open PDF: {e}")

    if doc.is_encrypted or doc.page_count == 0:
        raise PermanentError("PDF is encrypted or empty")

    tokens = []
    
    for page_idx in range(doc.page_count):
        page = doc[page_idx]
        rotation = page.rotation
        
        # normalize to unrotated visual orientation
        if rotation != 0:
            page.set_rotation(0)

        page_rect = page.rect
        page_num = page_idx + 1

        words = page.get_text("words", clip=fitz.Rect(-2000, -2000, 5000, 5000))
        words.sort(key=lambda w: (w[5], w[6], w[7]))
        
        if not words:
            # Fallback to OCR for scanned / image-based pages
            try:
                from rapidocr_onnxruntime import RapidOCR
                ocr_engine = RapidOCR()
                pix = page.get_pixmap(dpi=150)
                img_bytes = pix.tobytes("png")
                ocr_results, _ = ocr_engine(img_bytes)
                if ocr_results:
                    scale_x = page_rect.width / pix.width
                    scale_y = page_rect.height / pix.height
                    
                    ocr_words = []
                    for idx, res in enumerate(ocr_results):
                        box = res[0]
                        txt = res[1]
                        xs = [pt[0] * scale_x for pt in box]
                        ys = [pt[1] * scale_y for pt in box]
                        bx0, bx1 = min(xs), max(xs)
                        by0, by1 = min(ys), max(ys)
                        
                        for widx, w in enumerate(txt.split()):
                            ocr_words.append((bx0, by0, bx1, by1, w, idx, 0, widx))
                    words = ocr_words
            except Exception as e:
                print(f"Warning: OCR extraction failed on page {page_num}: {e}")

        if not words:
            continue

        traces = page.get_texttrace()
        drawings = page.get_drawings()

        tol = config.off_page_tolerance
        expanded_rect = fitz.Rect(
            page_rect.x0 - tol,
            page_rect.y0 - tol,
            page_rect.x1 + tol,
            page_rect.y1 + tol,
        )

        for w in words:
            x0, y0, x1, y1, text, block_no, line_no, word_no = w
            w_rect = fitz.Rect(x0, y0, x1, y1)
            w_center = w_rect.tl + (w_rect.br - w_rect.tl) / 2

            matched_trace = _find_matching_trace(w_rect, w_center, traces)

            hidden_rules = []

            # (c) bbox outside page (expand left/top negatively and right/bottom positively)
            if not page_rect.contains(w_rect) and not expanded_rect.contains(w_rect):
                hidden_rules.append("off_page_bbox")

            # (d) covered by opaque filled drawing in foreground, or same-color fill
            draw_reason = _drawing_hide_reason(
                w_rect, drawings, matched_trace=matched_trace, page_rect=page_rect
            )
            if draw_reason:
                hidden_rules.append(draw_reason)

            trace_color = matched_trace.get("color") if matched_trace else None
            trace_size = matched_trace.get("size", 12.0) if matched_trace else None
            trace_opacity = matched_trace.get("opacity", 1.0) if matched_trace else None

            if matched_trace:
                # (a) colour near-white
                if _is_color_near_white(trace_color, threshold=config.near_white_threshold):
                    hidden_rules.append("near_white_color")

                # (b) font size below threshold (must be non-empty glyph trace)
                if trace_size is not None and trace_size < config.tiny_font_threshold:
                    hidden_rules.append("tiny_font")

                # (e) invisible render mode or zero opacity
                if matched_trace.get("type", 0) == 3 or (trace_opacity is not None and trace_opacity == 0.0):
                    hidden_rules.append("invisible_render_or_zero_opacity")

            is_hidden = len(hidden_rules) > 0
            token_id = f"t{page_num}_{block_no}_{word_no}_{int(x0)}_{int(y0)}"
            bbox = BBox(x=x0, y=y0, w=x1 - x0, h=y1 - y0, page=page_num)

            if is_hidden:
                span_info = (
                    {
                        "seqno": matched_trace.get("seqno"),
                        "type": matched_trace.get("type"),
                        "colorspace": matched_trace.get("colorspace"),
                        "span_bbox": tuple(round(float(v), 2) for v in matched_trace.get("bbox", ())),
                    }
                    if matched_trace
                    else None
                )
                logger.warning(
                    "Hidden token detected: token_id=%s text=%r page=%d bbox=(%.2f,%.2f,%.2f,%.2f) "
                    "color=%s size=%s opacity=%s rules=%s span=%s",
                    token_id,
                    text[:64],
                    page_num,
                    x0,
                    y0,
                    x1,
                    y1,
                    trace_color,
                    trace_size,
                    trace_opacity,
                    hidden_rules,
                    span_info,
                )

            tokens.append(Token(
                id=token_id,
                text=text,
                page=page_num,
                bbox=bbox,
                block_id=f"b{page_num}_{block_no}",
                is_hidden=is_hidden
            ))

    return tokens
