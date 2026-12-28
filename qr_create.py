import base64
import html
import os

import sublime
import sublime_plugin

from .lib import qr

MAX_SCALE = 6  # pixels par module
MIN_SCALE = 3  # en dessous, un téléphone lit mal : ouverture dans un onglet
PADDING = 80  # marges, légende et bordures du popup

PAGE = """<body id="qr-code">
<style>
  body {{ background-color: #ffffff; color: #000000; margin: 0; padding: 16px; }}
  .caption {{ font-size: 1rem; padding-top: 8px; }}
</style>
<img src="data:image/png;base64,{data}" width="{side}" height="{side}">
<div class="caption">{caption}</div>
</body>"""


class QrCodeFromSelectionCommand(sublime_plugin.TextCommand):
    """Affiche un QR code contenant le texte sélectionné."""

    def is_visible(self):
        return any(not region.empty() for region in self.view.sel())

    is_enabled = is_visible

    def run(self, edit):
        view = self.view
        regions = [region for region in view.sel() if not region.empty()]
        text = "\n".join(view.substr(region) for region in regions)
        if text.endswith("\n"):
            text = text[:-1]  # sélection de ligne entière : casserait une URL
        if not text:
            return
        # Un grand QR code prend un temps perceptible : hors du thread principal.
        sublime.set_timeout_async(lambda: _encode(view, text, regions[0].end()))


def _encode(view, text, point):
    try:
        matrix = qr.encode(text)
    except ValueError as exc:
        message = "QR code : {}".format(exc)
        sublime.set_timeout(lambda: sublime.error_message(message))
        return
    sublime.set_timeout(lambda: _show(view, matrix, point))


def _show(view, matrix, point):
    window = view.window()
    if window is None:  # vue fermée pendant l'encodage
        return
    path = view.file_name()
    name = os.path.basename(path) if path else (view.name() or "untitled")
    caption = name + " - selection"
    modules = len(matrix) + 2 * qr.QUIET_ZONE
    width, height = view.viewport_extent()
    room = min(width, height - view.line_height()) - PADDING
    scale = min(MAX_SCALE, int(room // modules))
    if scale < MIN_SCALE:
        window.new_html_sheet("QR: " + name, _page(matrix, MAX_SCALE, caption))
        return
    view.show_popup(
        _page(matrix, scale, caption),
        location=_location(view, point, modules * scale + PADDING),
        max_width=int(width),
        max_height=int(height),
    )


def _page(matrix, scale, caption):
    # PNG deux fois plus fin que l'affichage, pour rester net en HiDPI.
    return PAGE.format(
        data=base64.b64encode(qr.to_png(matrix, scale * 2)).decode("ascii"),
        side=(len(matrix) + 2 * qr.QUIET_ZONE) * scale,
        caption=html.escape(caption),
    )


def _location(view, point, side):
    """Fin de la sélection si le popup tient dessous, sinon haut de la zone visible."""
    left, top = view.viewport_position()
    width, height = view.viewport_extent()
    x, y = view.text_to_layout(point)
    x, y = x - left, y - top
    if 0 <= x <= width - side and 0 <= y <= height - side - view.line_height():
        return point
    return view.layout_to_text((left, top))
